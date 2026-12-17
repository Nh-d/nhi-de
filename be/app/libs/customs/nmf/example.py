"""Topic modeling with sklearn.decomposition.NMF.

Run:  python -m app.libs.customs.nmf.example   (from the `be/` folder)

Idea: X (docs x terms, TF-IDF) ~= W (docs x topics) @ H (topics x terms)
  - each row of H is a topic: its largest weights are the topic's top words
  - each row of W says how much each topic appears in a document

Mathematical formulation
========================
Notation: n = number of documents (16), m = vocabulary size (109),
          k = number of topics (n_topics = 4), d = document index, t = term index.

1. TF-IDF matrix X ∈ R^(n x m), X ≥ 0   (TfidfVectorizer defaults)
       tf(t, d)  = number of times term t occurs in document d
       idf(t)    = ln( (1 + n) / (1 + df(t)) ) + 1,   df(t) = number of docs containing t
       X̃[d, t]   = tf(t, d) · idf(t)
       X[d, :]   = X̃[d, :] / ‖X̃[d, :]‖₂           (each document row has L2 norm 1)

2. NMF problem: find W ∈ R^(n x k) and H ∈ R^(k x m) such that X ≈ W H
       min_{W ≥ 0, H ≥ 0}  ½ ‖X − W H‖²_F  =  ½ Σ_d Σ_t ( X[d, t] − Σ_j W[d, j] · H[j, t] )²
   (beta_loss="frobenius", alpha_W = alpha_H = 0, so no regularization term.)
   Solver "cd" (coordinate descent): alternately fix H and update W, then fix W and
   update H, until the relative change in the loss is < tol.
   Initialization "nndsvda": W₀, H₀ come from the truncated SVD X ≈ U_k Σ_k V_kᵀ,
   keeping the non-negative parts; zero entries are filled with mean(X).

3. Reconstruction error (nmf.reconstruction_err_):
       err = ‖X − W H‖_F = sqrt( Σ_d Σ_t ( X − W H )[d, t]² )

4. Top words of topic j: the N terms with the largest weights in row H[j, :]
       TopWords(j) = argsort_desc( H[j, :] )[ :N ]        (N = 8)

5. Dominant topic of document d and its share:
       topic(d) = argmax_j W[d, j]
       share(d) = W[d, topic(d)] / Σ_j W[d, j]

6. New document x_new ∈ R^(1 x m) (nmf.transform): keep H fixed and solve
       w_new = argmin_{w ≥ 0}  ½ ‖x_new − w H‖²₂
       topic distribution: p_j = w_new[j] / Σ_i w_new[i]

7. Choosing k: compute err(k) for k = 2, …, 7. err(k) keeps decreasing as k grows,
   so pick the "elbow" where adding a topic no longer reduces the error much.
"""

import numpy as np
from sklearn.decomposition import NMF
from sklearn.feature_extraction.text import TfidfVectorizer

DOCUMENTS = [
    # deep learning / vision
    "Convolutional neural networks achieve state of the art accuracy in image classification.",
    "We train a deep neural network with dropout to improve image recognition accuracy.",
    "Transfer learning from pretrained convolutional networks "
    "reduces training time for vision tasks.",
    "Object detection in images using deep convolutional neural network architectures.",
    # natural language processing
    "Transformer language models learn contextual word embeddings from large text corpora.",
    "We fine tune a pretrained language model for text classification and sentiment analysis.",
    "Attention mechanisms improve machine translation between natural languages.",
    "Word embeddings capture semantic similarity between words in a text corpus.",
    # biology / medicine
    "Gene expression analysis reveals biomarkers for early cancer diagnosis in patients.",
    "Clinical trial results show the drug reduces tumor growth in cancer patients.",
    "Protein structure prediction helps understand gene function and disease mechanisms.",
    "Patients with chronic disease benefit from early diagnosis and personalized treatment.",
    # climate / environment
    "Rising global temperatures accelerate glacier melting and sea level rise.",
    "Climate models predict more extreme weather events due to carbon emissions.",
    "Reducing carbon emissions with renewable energy slows global climate change.",
    "Ocean temperature data shows warming trends linked to greenhouse gas emissions.",
]


def top_words(model: NMF, feature_names: np.ndarray, n_top: int = 8) -> list[list[str]]:
    """For each topic (row of H), return the n_top terms with the largest weights."""
    return [feature_names[topic.argsort()[::-1][:n_top]].tolist() for topic in model.components_]


def main(n_topics: int = 4) -> None:
    # 1. Text -> TF-IDF matrix X (NMF needs non-negative input; TF-IDF is fine)
    vectorizer = TfidfVectorizer(stop_words="english", max_df=0.95, min_df=1)
    X = vectorizer.fit_transform(DOCUMENTS)
    feature_names = vectorizer.get_feature_names_out()
    print(f"X shape (docs x terms): {X.shape}\n")

    # 2. Fit NMF: W = doc-topic weights, H = topic-term weights
    nmf = NMF(
        n_components=n_topics,  # type: ignore[arg-type]  # sklearn stub bug: int is valid
        init="nndsvda",  # deterministic, good for sparse text data
        max_iter=500,
        random_state=42,
    )
    W = nmf.fit_transform(X)
    H = nmf.components_
    print(f"W shape (docs x topics): {W.shape}, H shape (topics x terms): {H.shape}")
    print(f"Reconstruction error ||X - WH||_F: {nmf.reconstruction_err_:.4f}\n")

    # 3. Top words per topic
    print("=== Top words per topic ===")
    for i, words in enumerate(top_words(nmf, feature_names)):
        print(f"Topic {i}: {', '.join(words)}")

    # 4. Dominant topic for each document
    print("\n=== Dominant topic per document ===")
    for doc, weights in zip(DOCUMENTS, W, strict=True):
        topic = weights.argmax()
        share = weights[topic] / (weights.sum() or 1)
        print(f"[Topic {topic} | {share:.0%}] {doc[:70]}")

    # 5. Use the fitted model on a new document
    new_doc = ["A neural network model for detecting cancer in medical images."]
    w_new = nmf.transform(vectorizer.transform(new_doc))[0]
    dist = w_new / (w_new.sum() or 1)
    print(f"\nNew doc: {new_doc[0]}")
    print("Topic distribution:", {f"Topic {i}": f"{p:.0%}" for i, p in enumerate(dist)})


def choose_n_topics(k_values=range(2, 8)) -> None:
    """Rough way to choose the number of topics: look for the 'elbow' in the error."""
    X = TfidfVectorizer(stop_words="english").fit_transform(DOCUMENTS)
    print("\n=== Reconstruction error by number of topics ===")
    for k in k_values:
        model = NMF(n_components=k, init="nndsvda", max_iter=500, random_state=42)  # type: ignore[arg-type]
        err = model.fit(X).reconstruction_err_
        print(f"k={k}: {err:.4f}")


if __name__ == "__main__":
    main(n_topics=4)
    choose_n_topics()
