"""Shared schema building blocks."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

Currency = Annotated[str, Field(pattern=r"^[A-Z]{3}$", examples=["KES"])]
MinorAmount = Annotated[int, Field(ge=0, description="Integer minor units (cents). Never floats.")]
Score1to5 = Annotated[int, Field(ge=1, le=5)]


class APIModel(BaseModel):
    """Base for response models: built from ORM objects."""

    model_config = ConfigDict(from_attributes=True)
