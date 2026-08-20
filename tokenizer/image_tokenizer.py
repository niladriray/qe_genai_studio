from .base_tokenizer import BaseTokenizer


class ImageTokenizer(BaseTokenizer):
    """CLIP image tokenizer.

    The HuggingFace import is deferred to construction time so that merely
    importing the `tokenizer` package (which `TextTokenizer` callers do)
    never pulls in sentence-transformers / torch. On a deployment without
    HuggingFace access, nothing breaks unless this class is instantiated.
    """

    def __init__(self, model_name="openai/clip-vit-base-patch32"):
        from langchain_huggingface import HuggingFaceEmbeddings

        self.embeddings = HuggingFaceEmbeddings(model_name=model_name)

    def tokenize(self, input_data):
        embeddings = self.embeddings.embed_documents([input_data])
        print(f"Tokenized image into {len(embeddings)} embeddings.")
        return embeddings

    def detokenize(self, tokens):
        return "Detokenization not applicable for image embeddings."
