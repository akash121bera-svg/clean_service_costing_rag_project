from fastapi import FastAPI, UploadFile

app = FastAPI()

@app.get("/")
def home():
    return {
        "message": "Service Costing API Running"
    }

@app.post("/upload")
async def upload_file(file: UploadFile):

    return {
        "uploaded_file": file.filename
    }
