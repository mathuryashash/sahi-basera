#!/usr/bin/env python3
import aws_cdk as cdk

from sahibasera_stack import SahiBaseraStack

app = cdk.App()
# No env on purpose: the stack synthesizes with no AWS credentials.
# `cdk deploy` takes the account and region from the CLI profile (ap-south-1 for this project).
SahiBaseraStack(app, "SahiBasera")
app.synth()
