import os
import pandas as pd
import fitz

def load_csv_data(csv_dir):

    documents = []

    for file in os.listdir(csv_dir):

        if file.endswith(".csv"):

            path = os.path.join(csv_dir, file)

            df = pd.read_csv(path)

            documents.append(df.to_string())

    return documents


def load_pdf_data(pdf_dir):

    documents = []

    for file in os.listdir(pdf_dir):

        if file.endswith(".pdf"):

            path = os.path.join(pdf_dir, file)

            doc = fitz.open(path)

            text = ""

            for page in doc:
                text += page.get_text()

            documents.append(text)

    return documents
