# This file was auto-generated from the ByteIt API definition.

import typing

import pydantic
from ..core.pydantic_utilities import UniversalBaseModel


class ReconciliationDocument(UniversalBaseModel):
    name: str = pydantic.Field()
    """
    The name the rules use for this document.
    """

    input_job_ids: typing.List[str] = pydantic.Field()
    """
    The jobs whose results make up this document.
    """

    model_config: typing.ClassVar[pydantic.ConfigDict] = pydantic.ConfigDict(extra="allow", frozen=True)
