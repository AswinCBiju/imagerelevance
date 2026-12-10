from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Path
from pydantic import BaseModel, Field

from app import services
from app.db import BudgetExceeded, migrate


@asynccontextmanager
async def lifespan(app: FastAPI):
    migrate()
    yield


app = FastAPI(title="Image matching engine", lifespan=lifespan)


class PostIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=20000)


def _run(fn, *args):
    """Call a service function and turn its errors into clean 4xx/5xx responses."""
    try:
        return fn(*args)
    except services.NotFound as e:
        raise HTTPException(status_code=404, detail=str(e))
    except BudgetExceeded as e:
        raise HTTPException(status_code=429, detail=f"budget limit: {e}")
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"upstream AI error: {type(e).__name__}")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/posts", status_code=201)
def create_post(post: PostIn):
    return _run(services.create_post, post.title.strip(), post.body.strip())


@app.get("/posts")
def list_posts():
    return _run(services.all_posts)


@app.get("/posts/{post_id}")
def get_post(post_id: int = Path(ge=1)):
    return _run(services.post_detail, post_id)


@app.get("/posts/{post_id}/images")
def post_images(post_id: int = Path(ge=1)):
    return _run(services.suggest_for_post, post_id)