from pydantic import BaseModel, Field
from enum import Enum


class Category(str, Enum):
    animal = "animal"
    bird = "bird"
    plant = "plant"
    food = "food"
    vehicle = "vehicle"
    building = "building"
    landscape = "landscape"
    person = "person"
    technology = "technology"
    furniture = "furniture"
    other = "other"

class ImageTags(BaseModel):
    subject: str = Field(min_length=1)
    category: Category
    attributes: list[str]
    caption: str = Field(min_length=1)
    confidence: float = Field(ge=0.0, le=1.0)