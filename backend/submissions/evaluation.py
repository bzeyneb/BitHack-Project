
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from rest_framework.exceptions import ValidationError


def parse_decimal(value, label):

    if isinstance(value, bool):
        raise ValidationError(
            f"{label} doit être une valeur numérique."
        )

    try:
        number = Decimal(str(value))

    except (InvalidOperation, ValueError, TypeError) as exc:

        raise ValidationError(
            f"{label} doit être une valeur numérique."
        ) from exc

    if not number.is_finite():

        raise ValidationError(
            f"{label} doit être une valeur numérique finie."
        )

    return number


def calculate_weighted_score(*, criteria, scores):

    # Validate event criteria configuration
    if not isinstance(criteria, list) or not criteria:

        raise ValidationError(
            "Aucun critère d'évaluation n'est configuré."
        )

    if not isinstance(scores, dict):

        raise ValidationError(
            "Le format des notes est invalide."
        )

    weights = {}

    # Validate criteria and weights
    for criterion in criteria:

        if not isinstance(criterion, dict):

            raise ValidationError(
                "Configuration des critères invalide."
            )

        name = criterion.get("name")

        if not isinstance(name, str) or not name.strip():

            raise ValidationError(
                "Le nom du critère est obligatoire."
            )

        name = name.strip()

        if name in weights:

            raise ValidationError(
                f"Critère dupliqué : {name}."
            )

        weight = parse_decimal(
            criterion.get("weight"),
            f"Poids de {name}"
        )

        if weight <= 0 or weight > 100:

            raise ValidationError(
                f"Le poids de {name} doit être entre 0 et 100, strictement positif."
            )

        weights[name] = weight

    # Check missing or unexpected criteria
    expected_criteria = set(weights.keys())

    received_criteria = set(scores.keys())

    missing = expected_criteria - received_criteria

    unexpected = received_criteria - expected_criteria

    if missing:

        raise ValidationError({
            "scores": "Critères manquants : " + ", ".join(sorted(missing))
        })

    if unexpected:

        raise ValidationError({
            "scores": "Critères inconnus : " + ", ".join(
                sorted(str(item) for item in unexpected)
            )
        })

    weighted_sum = Decimal("0")

    total_weight = sum(
        weights.values(),
        Decimal("0")
    )

    # Validate scores and calculate weighted sum
    for name, weight in weights.items():

        score = parse_decimal(
            scores[name],
            f"Note de {name}"
        )

        if score < 0 or score > 100:

            raise ValidationError({
                "scores": f"La note de {name} doit être comprise entre 0 et 100."
            })

        weighted_sum += score * weight

    # Calculate final weighted score
    global_score = weighted_sum / total_weight

    return global_score.quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )
