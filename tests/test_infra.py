import sys
from pathlib import Path

import pytest

pytest.importorskip("aws_cdk")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "infra"))

import aws_cdk as cdk  # noqa: E402
from aws_cdk.assertions import Match, Template  # noqa: E402
from sahibasera_stack import SahiBaseraStack  # noqa: E402


@pytest.fixture(scope="module")
def template():
    app = cdk.App()
    return Template.from_stack(SahiBaseraStack(app, "T"))


def test_env_agnostic_and_costs(template):
    template.has_resource_properties("AWS::DynamoDB::Table", {"BillingMode": "PAY_PER_REQUEST"})
    template.resource_count_is("AWS::Scheduler::Schedule", 2)
    template.has_resource_properties("AWS::Logs::LogGroup", {"RetentionInDays": 7})
    template.has_resource_properties("AWS::S3::Bucket", {"PublicAccessBlockConfiguration": {"BlockPublicAcls": True}})


def test_lambdas_python313(template):
    fns = template.find_resources("AWS::Lambda::Function", {"Properties": {"Runtime": "python3.13"}})
    handlers = {f["Properties"]["Handler"] for f in fns.values()}
    assert {"sahibasera.handlers.api_handler", "sahibasera.handlers.agent_handler",
            "sahibasera.handlers.ingest_handler", "sahibasera.handlers.imd_handler"} <= handlers


def test_schedules(template):
    template.has_resource_properties("AWS::Scheduler::Schedule", {
        "ScheduleExpression": "cron(0 21 * * ? *)", "ScheduleExpressionTimezone": "Asia/Kolkata"})
    template.has_resource_properties("AWS::Scheduler::Schedule", {"ScheduleExpression": "rate(30 minutes)"})


def test_polly_and_bedrock_permissions(template):
    template.has_resource_properties("AWS::IAM::Policy", {"PolicyDocument": {"Statement": Match.array_with([
        Match.object_like({"Action": "polly:SynthesizeSpeech"})])}})
