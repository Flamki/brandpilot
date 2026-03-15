from __future__ import annotations

import boto3

from app.config import Settings


def create_boto3_session(settings: Settings) -> boto3.session.Session:
    return create_boto3_session_from_values(
        aws_region=settings.aws_region,
        aws_profile=settings.aws_profile,
    )


def create_boto3_session_from_values(
    aws_region: str,
    aws_profile: str = "",
) -> boto3.session.Session:
    if aws_profile:
        return boto3.session.Session(profile_name=aws_profile, region_name=aws_region)
    return boto3.session.Session(region_name=aws_region)
