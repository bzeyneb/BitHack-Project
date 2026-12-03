
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


def calculate_similarity(submission, reviewers):
    """
    Calculate textual similarity between a scientific
    submission and eligible reviewers' expertise.
    """

    reviewers = list(reviewers)

    if not reviewers:
        return []

    # 1. Prepare article content
    article_text = " ".join([
        submission.title or "",
        submission.abstract or "",
        submission.keywords or "",
        submission.keywords or "",
        submission.theme.name or "",
    ])

    # 2. Prepare reviewers' expertise
    reviewer_texts = [
        reviewer.expertise or ""
        for reviewer in reviewers
    ]

    documents = [article_text] + reviewer_texts

    # 3. TF-IDF vectorization
    vectorizer = TfidfVectorizer(
        lowercase=True,
        strip_accents="unicode",
        ngram_range=(1, 2),
        sublinear_tf=True
    )

    try:
        tfidf_matrix = vectorizer.fit_transform(documents)

        # 4. Cosine similarity
        similarities = cosine_similarity(
            tfidf_matrix[0:1],
            tfidf_matrix[1:]
        ).flatten()

    except ValueError as exc:
        if "empty vocabulary" not in str(exc):
            raise
        similarities = [0.0] * len(reviewers)

    # 5. Prepare ranking
    results = []

    for reviewer, similarity in zip(reviewers, similarities):
        results.append({
            "reviewer": reviewer,
            "similarity": round(float(similarity) * 100, 2)
        })

    # 6. Sort by similarity
    results.sort(
        key=lambda item: (
            -item["similarity"],
            item["reviewer"].id
        )
    )

    return results
