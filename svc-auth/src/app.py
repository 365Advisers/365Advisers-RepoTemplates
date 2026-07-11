from fastapi import FastAPI

app = FastAPI(title="365 Advisers Auth Service")

@app.get("/")
def read_root():
    return {"message": "365 Advisers Auth Service", "status": "ok"}

@app.get("/health")
def health():
    return {"status": "healthy"}
