from pathlib import Path

import aws_cdk as cdk
from aws_cdk import (
    Duration,
    RemovalPolicy,
    Stack,
    aws_apigatewayv2 as apigw,
    aws_apigatewayv2_integrations as apigw_int,
    aws_cloudfront as cf,
    aws_cloudfront_origins as origins,
    aws_dynamodb as ddb,
    aws_iam as iam,
    aws_lambda as _lambda,
    aws_logs as logs,
    aws_s3 as s3,
    aws_s3_deployment as s3deploy,
    aws_scheduler as scheduler,
)
from constructs import Construct

REPO = Path(__file__).resolve().parent.parent
LAYER_DIR = Path(__file__).resolve().parent / "layer"  # built by scripts/build_layer.sh (strands-agents)

# Keep in one place. Exact id to be confirmed when the AWS account can call Bedrock.
BEDROCK_MODEL_ID = "apac.amazon.nova-lite-v1:0"


class SahiBaseraStack(Stack):
    """S3 + CloudFront site, HTTP API, three Lambdas, DynamoDB on demand, EventBridge schedules.

    Cost safety: on-demand DynamoDB, no provisioned concurrency, no NAT, no VPC, 1-week logs.
    """

    def __init__(self, scope: Construct, cid: str, **kwargs) -> None:
        super().__init__(scope, cid, **kwargs)

        bucket = s3.Bucket(
            self, "Bucket",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            enforce_ssl=True,
            versioned=True,
            removal_policy=RemovalPolicy.DESTROY,
            auto_delete_objects=True,
        )
        table = ddb.Table(
            self, "Table",
            partition_key=ddb.Attribute(name="pk", type=ddb.AttributeType.STRING),
            billing_mode=ddb.BillingMode.PAY_PER_REQUEST,
            removal_policy=RemovalPolicy.DESTROY,
        )

        # Lambda code: the sahibasera package plus data/ (geocode cache, seed snapshots).
        code = _lambda.Code.from_asset(
            str(REPO),
            exclude=["*", ".*", "!sahibasera", "!sahibasera/**", "!data", "!data/**", "**/__pycache__", "data/store"],
        )
        layers = []
        if LAYER_DIR.exists():
            layers.append(_lambda.LayerVersion(
                self, "StrandsLayer", code=_lambda.Code.from_asset(str(LAYER_DIR)),
                compatible_runtimes=[_lambda.Runtime.PYTHON_3_13],
                compatible_architectures=[_lambda.Architecture.ARM_64],
                description="strands-agents and its dependencies"))
        env = {"TABLE_NAME": table.table_name, "BUCKET_NAME": bucket.bucket_name,
               "BUCKET_OWNER": self.account}

        def fn(name: str, handler: str, timeout: int, memory: int, extra_env: dict | None = None,
               with_layer: bool = False) -> _lambda.Function:
            return _lambda.Function(
                self, name,
                runtime=_lambda.Runtime.PYTHON_3_13,
                architecture=_lambda.Architecture.ARM_64,
                handler=handler, code=code,
                timeout=Duration.seconds(timeout), memory_size=memory,
                environment={**env, **(extra_env or {})},
                layers=layers if with_layer else [],
                log_group=logs.LogGroup(self, f"{name}Logs", retention=logs.RetentionDays.ONE_WEEK,
                                        removal_policy=RemovalPolicy.DESTROY),
            )

        api_fn = fn("ApiFn", "sahibasera.handlers.api_handler", 15, 256)
        agent_fn = fn("AgentFn", "sahibasera.handlers.agent_handler", 60, 512, {
            "USE_BEDROCK": "1" if layers else "0",  # without the strands layer the agent uses its fallback
            "POLLY_ENABLED": "1",
            "BEDROCK_MODEL_ID": BEDROCK_MODEL_ID,
        }, with_layer=True)
        ingest_fn = fn("IngestFn", "sahibasera.handlers.ingest_handler", 120, 512)
        imd_fn = fn("ImdFn", "sahibasera.handlers.imd_handler", 60, 256)

        for f in (api_fn, agent_fn):
            table.grant_read_data(f)
        for f in (ingest_fn, imd_fn):
            table.grant_read_write_data(f)
            bucket.grant_put(f)
        bucket.grant_read_write(agent_fn, "audio/*")

        agent_fn.add_to_role_policy(iam.PolicyStatement(
            actions=["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
            resources=[
                "arn:aws:bedrock:*::foundation-model/amazon.nova-*",
                f"arn:aws:bedrock:*:{self.account}:inference-profile/*.amazon.nova-*",
            ]))
        # Polly SynthesizeSpeech has no resource-level scoping for plain text input (only optional
        # lexicons), so "*" is the narrowest valid resource. The action list is the limit.
        agent_fn.add_to_role_policy(iam.PolicyStatement(
            actions=["polly:SynthesizeSpeech"], resources=["*"]))  # NOSONAR

        # HTTP API: POST /api/ask -> agent, every other /api/* route -> api
        # No CORS: the browser calls /api/* on the same CloudFront origin, so no cross-origin access is granted.
        http = apigw.HttpApi(self, "HttpApi")
        http.add_routes(path="/api/ask", methods=[apigw.HttpMethod.POST],
                        integration=apigw_int.HttpLambdaIntegration("AskInt", agent_fn))
        http.add_routes(path="/api/{proxy+}", methods=[apigw.HttpMethod.GET],
                        integration=apigw_int.HttpLambdaIntegration("ApiInt", api_fn))

        # CloudFront: static site from S3 (prefix site/), /api/* to the HTTP API (not cached)
        api_origin = origins.HttpOrigin(
            f"{http.api_id}.execute-api.{self.region}.{self.url_suffix}")
        dist = cf.Distribution(
            self, "Cdn",
            default_root_object="index.html",
            default_behavior=cf.BehaviorOptions(
                origin=origins.S3BucketOrigin.with_origin_access_control(bucket, origin_path="/site"),
                viewer_protocol_policy=cf.ViewerProtocolPolicy.REDIRECT_TO_HTTPS),
            additional_behaviors={
                "/api/*": cf.BehaviorOptions(
                    origin=api_origin,
                    viewer_protocol_policy=cf.ViewerProtocolPolicy.HTTPS_ONLY,
                    allowed_methods=cf.AllowedMethods.ALLOW_ALL,
                    cache_policy=cf.CachePolicy.CACHING_DISABLED,
                    origin_request_policy=cf.OriginRequestPolicy.ALL_VIEWER_EXCEPT_HOST_HEADER),
            },
            price_class=cf.PriceClass.PRICE_CLASS_200,
        )

        web_dir = REPO / "web"
        if web_dir.exists():
            s3deploy.BucketDeployment(
                self, "Site", sources=[s3deploy.Source.asset(str(web_dir))],
                destination_bucket=bucket, destination_key_prefix="site",
                distribution=dist, distribution_paths=["/*"])

        # EventBridge Scheduler: nightly DUSIB ingest 21:00 IST, IMD check every 30 minutes
        sched_role = iam.Role(self, "SchedulerRole", assumed_by=iam.ServicePrincipal("scheduler.amazonaws.com"))
        for f in (ingest_fn, imd_fn):
            f.grant_invoke(sched_role)
        off = scheduler.CfnSchedule.FlexibleTimeWindowProperty(mode="OFF")
        scheduler.CfnSchedule(
            self, "NightlyIngest", flexible_time_window=off,
            schedule_expression="cron(0 21 * * ? *)", schedule_expression_timezone="Asia/Kolkata",
            target=scheduler.CfnSchedule.TargetProperty(arn=ingest_fn.function_arn, role_arn=sched_role.role_arn))
        scheduler.CfnSchedule(
            self, "ImdCheck", flexible_time_window=off,
            schedule_expression="rate(30 minutes)",
            target=scheduler.CfnSchedule.TargetProperty(arn=imd_fn.function_arn, role_arn=sched_role.role_arn))

        cdk.CfnOutput(self, "SiteUrl", value=f"https://{dist.distribution_domain_name}")
        cdk.CfnOutput(self, "ApiUrl", value=http.api_endpoint)
        cdk.CfnOutput(self, "IngestFunctionName", value=ingest_fn.function_name)
        cdk.CfnOutput(self, "ImdFunctionName", value=imd_fn.function_name)
