
import os
import numpy as np

MODE = os.getenv("MODE", "local")

class Vectorizer:
    def __init__(self, mode: str = "local"):
        self.mode = mode
        if mode == "gcp":
            from google.cloud import aiplatform
            aiplatform.init(project=os.getenv("GCP_PROJECT"), location=os.getenv("GCP_LOCATION","us-central1"))
            from vertexai.language_models import TextEmbeddingModel
            self.model = TextEmbeddingModel.from_pretrained("text-embedding-004")
        else:
            from sentence_transformers import SentenceTransformer
            self.model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")

    def encode(self, texts):
        if self.mode == "gcp":
            # Vertex returns list of objects; normalize to numpy
            out = []
            # batch if needed
            for t in texts:
                emb = self.model.get_embeddings([t])[0].values
                out.append(np.array(emb, dtype="float32"))
            return np.stack(out, axis=0)
        else:
            embs = self.model.encode(texts, normalize_embeddings=True)
            return np.array(embs, dtype="float32")
