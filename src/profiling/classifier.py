from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


VOCABULARY = {
    "email": "email e-mail mail surel alamat surel courriel",
    "phone": "phone telephone mobile telepon ponsel nomor telepon",
    "postcode": "postcode postal code zip code kode pos zipcode",
    "name": "full name nama lengkap first name surname",
    "id": "identifier customer id order id kode pengenal nomor identitas",
    "date": "date tanggal timestamp waktu datetime",
}


def classify(names):
    vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4))
    references = vectorizer.fit_transform(VOCABULARY.values())
    samples = vectorizer.transform(
        [name.replace("_", " ").replace("-", " ") for name in names]
    )
    scores = cosine_similarity(samples, references)
    labels = list(VOCABULARY)
    return {
        name: (labels[row.argmax()] if row.max() >= 0.28 else None)
        for name, row in zip(names, scores)
    }
