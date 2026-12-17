from pydantic import BaseModel, ConfigDict, Field, field_validator


class OrderInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    customer: str = Field(min_length=1, max_length=100)
    product_id: str = Field(min_length=1, max_length=30)
    quantity: int = Field(ge=1, le=100, strict=True)

    @field_validator("customer", "product_id")
    @classmethod
    def trim(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("Cannot be blank")
        return value


