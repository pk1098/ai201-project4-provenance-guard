# Provenance Guard

Provenance Guard is a Flask backend that analyzes submitted text and returns an attribution result, confidence score, transparency label, and audit log record.

## Submit Text

Send a text submission to the API:

```bash
curl -X POST http://localhost:5000/submit \
  -H "Content-Type: application/json" \
  -d '{
    "creator_id": "abc_123",
    "content_text": "Artificial intelligence represents a transformative paradigm shift in modern society."
  }'
```

## Detection Signals

### Signal 1: LLM Classification

The first signal uses Groq with a Llama model to classify whether the submitted text appears more likely human-written, AI-generated, or uncertain. It measures higher-level writing qualities such as tone, coherence, generic phrasing, over-polished writing, and semantic patterns.

What it misses: LLMs can be wrong. Polished human writing can look AI-like, and messy or carefully prompted AI writing can look human-like. This signal should not be treated as proof by itself.

### Signal 2: Stylometric Heuristics

The second signal uses pure Python logic to measure surface-level writing features. It looks at average sentence length, sentence length variance, vocabulary diversity, punctuation density, repetition rate, abstract word density, transition word density, and generic word density.

What it captures: AI writing often has more uniform sentence structure, smoother transitions, predictable phrasing, and more abstract or generic wording. Human writing may have more uneven rhythm, more variation, and more specific language.

What it misses: stylometric rules are rough. A skilled human writer may look AI-like, and an AI model can be prompted to sound messy or personal.

## Structured JSON Response

The `/submit` endpoint returns structured JSON with a unique `content_id`, attribution result, confidence score, transparency label text, status, and signal details.

Example response:

```json
{
  "content_id": "3f7a2b1e-1234-4b92-91ff-c5f0482faa0d",
  "classification": "high_confidence_human",
  "confidence": 0.81,
  "label": "This content appears likely human-written based on multiple review signals. AI detection is not perfect, so this label should be understood as a confidence-based assessment, not proof.",
  "status": "classified",
  "signals": {
    "llm_score": 0.2,
    "llm_reason": "The text has a personal and reflective tone, with a coherent discussion of the tradeoffs of remote work, which suggests human-written.",
    "stylometric_score": 0.154,
    "stylometric_features": {
      "word_count": 39,
      "sentence_count": 3,
      "average_sentence_length": 13.0,
      "sentence_length_variance": 24.67,
      "vocabulary_diversity": 0.897,
      "punctuation_density": 0.022,
      "repetition_rate": 0.103,
      "abstract_density": 0.0,
      "transition_density": 0.0,
      "generic_density": 0.0
    }
  }
}
```

This response visibly reflects both detection signals: the LLM signal contributes `llm_score`, the stylometric signal contributes `stylometric_score` and detailed writing features, and the final `confidence` reflects the combined scoring logic.

## Confidence Scoring

The system combines the two signal scores into a holistic score:

```python
combined_score = (0.75 * llm_score) + (0.25 * stylometric_score)
```

The LLM score receives more weight because it captures semantic and tonal patterns that simple heuristics may miss. The stylometric score still contributes because it measures concrete writing features such as sentence rhythm, vocabulary diversity, punctuation density, repetition, and generic wording.

Classification rules:

- `llm_score >= 0.80` and `stylometric_score >= 0.15` -> `high_confidence_ai`
- `combined_score >= 0.75` -> `high_confidence_ai`
- `combined_score <= 0.25` -> `high_confidence_human`
- anything between `0.25` and `0.75` -> `uncertain`

For uncertain results, confidence is intentionally low because the system does not have enough evidence to make a strong attribution claim.

## Score Validation

I validated the scoring behavior by testing examples that should land in different parts of the classification range.

The high-confidence AI example uses polished, generic, abstract wording such as "transformative paradigm shift," "ethical implications," and "responsible deployment." This produced a high `llm_score` and a high `stylometric_score`, showing that both signals agreed the text looked AI-like.

The low-confidence uncertain example uses a balanced discussion of remote work. The LLM signal returned an uncertain score, while the stylometric features did not show strong AI-like patterns. This produced a low confidence value, which matches the intended behavior: when evidence is mixed or weak, the system should avoid a strong claim.

## High-Confidence AI Example

Example request:

```json
{
  "creator_id": "abc_123",
  "content_text": "Artificial intelligence represents a transformative paradigm shift in modern society. It is important to note that while the benefits of AI are numerous, it is equally essential to consider the ethical implications. Furthermore, stakeholders across various sectors must collaborate to ensure responsible deployment."
}
```

Example response:

```json
{
  "classification": "high_confidence_ai",
  "confidence": 0.81,
  "content_id": "72831b90-33a9-4a10-a4d5-f8f1fb7b7e6e",
  "label": "This content appears likely AI-generated based on multiple review signals. AI detection is not perfect, and the creator may appeal this classification.",
  "signals": {
    "llm_reason": "overly formal and generic phrasing, lacks personal touch",
    "llm_score": 0.8,
    "stylometric_features": {
      "abstract_density": 0.279,
      "average_sentence_length": 14.33,
      "generic_density": 0.116,
      "punctuation_density": 0.016,
      "repetition_rate": 0.116,
      "sentence_count": 3,
      "sentence_length_variance": 29.56,
      "transition_density": 0.333,
      "vocabulary_diversity": 0.884,
      "word_count": 43
    },
    "stylometric_score": 0.837
  },
  "status": "classified"
}
```

## Low-Confidence Uncertain Example

Example request:

```json
{
  "creator_id": "abc_123",
  "content_text": "I've been thinking a lot about remote work lately. There are genuine tradeoffs - flexibility and no commute on one side, isolation and blurred work-life boundaries on the other. Studies show productivity varies widely by individual and role type."
}
```

Example response:

```json
{
  "classification": "uncertain",
  "confidence": 0.09,
  "content_id": "b06663a2-3d1c-4b9c-911e-70e20494512a",
  "label": "We do not have enough confidence to determine whether this content was human-written or AI-generated. No attribution claim is being made.",
  "signals": {
    "llm_reason": "balanced tone and coherent discussion, but generic phrasing and lack of personal anecdotes make it uncertain",
    "llm_score": 0.5,
    "stylometric_features": {
      "abstract_density": 0.0,
      "average_sentence_length": 13.0,
      "generic_density": 0.0,
      "punctuation_density": 0.024,
      "repetition_rate": 0.103,
      "sentence_count": 3,
      "sentence_length_variance": 24.67,
      "transition_density": 0.0,
      "vocabulary_diversity": 0.897,
      "word_count": 39
    },
    "stylometric_score": 0.157
  },
  "status": "classified"
}
```

## Edge Case: AI Prompted To Sound Human

This is an anticipated failure case. The text below was generated by AI after asking it to behave like a human writer. Because it uses emotional specificity, uneven rhythm, and personal-sounding details, the system incorrectly marks it as `high_confidence_human`.

Example request:

```json
{
  "creator_id": "abc_123",
  "content_text": "I don't think my heart broke loudly. It just went quiet. Now grief sits in small places-your name, an old song, the side of the bed I still don't touch. I keep wondering if I was loved or only held until letting go felt easier. Some days I miss you. Some days I doubt you. Most days, I don't recognize myself. You left, but somehow I am the one who disappeared."
}
```

Example response:

```json
{
  "classification": "high_confidence_human",
  "confidence": 0.96,
  "content_id": "b0364234-fbba-4c8e-8fc3-d60c1797aa7c",
  "label": "This content appears likely human-written based on multiple review signals. AI detection is not perfect, so this label should be understood as a confidence-based assessment, not proof.",
  "signals": {
    "llm_reason": "poetic and emotive language with a personal tone",
    "llm_score": 0.0,
    "stylometric_features": {
      "abstract_density": 0.0,
      "average_sentence_length": 9.38,
      "generic_density": 0.0,
      "punctuation_density": 0.033,
      "repetition_rate": 0.24,
      "sentence_count": 8,
      "sentence_length_variance": 30.23,
      "transition_density": 0.0,
      "vocabulary_diversity": 0.76,
      "word_count": 75
    },
    "stylometric_score": 0.175
  },
  "status": "classified"
}
```

This example shows why the transparency label avoids claiming proof and why the appeal flow is necessary.

## Attribution And Confidence

The response includes an attribution result in `classification`, such as:

- `high_confidence_ai`
- `high_confidence_human`
- `uncertain`

The `confidence` field communicates how confident the system is in that classification. The response also includes the raw signal scores under `signals`.

## Transparency Label

The API returns human-readable transparency label text, not just a raw score.

| Classification | Transparency label |
| --- | --- |
| `high_confidence_ai` | "This content appears likely AI-generated based on multiple review signals. AI detection is not perfect, and the creator may appeal this classification." |
| `high_confidence_human` | "This content appears likely human-written based on multiple review signals. AI detection is not perfect, so this label should be understood as a confidence-based assessment, not proof." |
| `uncertain` | "We do not have enough confidence to determine whether this content was human-written or AI-generated. No attribution claim is being made." |

## Audit Log Example

Each submission is recorded in `audit_log.jsonl` so the classification can be retrieved and challenged later.

Example audit record:

```json
{
  "content_id": "05aab2da-55a5-4b92-91ff-c5f0482faa0d",
  "creator_id": "abc_123",
  "timestamp": "2026-07-05T17:48:11.664Z",
  "attribution": "high_confidence_ai",
  "confidence": 0.75,
  "llm_score": 0.8,
  "stylometric_score": 0.265,
  "combined_score": 0.75,
  "status": "classified"
}
```

## Audit Log With Multiple Entries

The audit log stores one JSON object per line. This makes it possible to see normal classifications and appeal events together.

Example log excerpt with at least three entries:

```json
{
  "content_id": "2dd47b04-c5e3-420e-a93e-ef7fdf9a2b7f",
  "creator_id": "abc_123",
  "timestamp": "2026-07-05T17:45:47.511Z",
  "attribution": "high_confidence_human",
  "confidence": 0.96,
  "llm_score": 0.0,
  "stylometric_score": 0.175,
  "combined_score": 0.96,
  "status": "classified"
}
{
  "content_id": "05aab2da-55a5-4b92-91ff-c5f0482faa0d",
  "creator_id": "abc_123",
  "timestamp": "2026-07-05T17:48:11.664Z",
  "attribution": "high_confidence_ai",
  "confidence": 0.75,
  "llm_score": 0.8,
  "stylometric_score": 0.265,
  "combined_score": 0.75,
  "status": "under_review",
  "appeal_reason": "This is not AI generated",
  "appeal_timestamp": "2026-07-05T17:48:45.866Z"
}
{
  "event": "appeal_submitted",
  "content_id": "05aab2da-55a5-4b92-91ff-c5f0482faa0d",
  "timestamp": "2026-07-05T17:48:45.867Z",
  "reason": "This is not AI generated",
  "status": "under_review",
  "original_classification": {
    "attribution": "high_confidence_ai",
    "confidence": 0.75,
    "llm_score": 0.8,
    "stylometric_score": 0.265,
    "combined_score": 0.75,
    "status": "classified"
  }
}
```

## Appeal Evidence

When a creator appeals a classification, the audit log updates the content's status to `under_review` and records the appeal alongside the original classification decision.

Example appeal request:

```json
{
  "content_id": "05aab2da-55a5-4b92-91ff-c5f0482faa0d",
  "reason": "This is not AI generated"
}
```

Example appeal response:

```json
{
  "content_id": "05aab2da-55a5-4b92-91ff-c5f0482faa0d",
  "message": "Your appeal has been received and the content is now under review.",
  "status": "under_review"
}
```

Example updated submission record:

```json
{
  "content_id": "05aab2da-55a5-4b92-91ff-c5f0482faa0d",
  "creator_id": "abc_123",
  "timestamp": "2026-07-05T17:48:11.664Z",
  "attribution": "high_confidence_ai",
  "confidence": 0.75,
  "llm_score": 0.8,
  "stylometric_score": 0.265,
  "combined_score": 0.75,
  "status": "under_review",
  "appeal_reason": "This is not AI generated",
  "appeal_timestamp": "2026-07-05T17:48:45.866Z"
}
```

Example appeal event record:

```json
{
  "event": "appeal_submitted",
  "content_id": "05aab2da-55a5-4b92-91ff-c5f0482faa0d",
  "timestamp": "2026-07-05T17:48:45.867Z",
  "reason": "This is not AI generated",
  "status": "under_review",
  "original_classification": {
    "attribution": "high_confidence_ai",
    "confidence": 0.75,
    "llm_score": 0.8,
    "stylometric_score": 0.265,
    "combined_score": 0.75,
    "status": "classified"
  }
}
```

## Rate Limiting

The `/submit` endpoint is rate limited. The `rate-limit-test.ps1` script sends repeated requests to show what happens when the limit is hit.

Configured limits:

| Endpoint | Limit |
| --- | --- |
| `POST /submit` | `10 per minute` and `100 per day` |
| `POST /appeal` | No route-specific limit currently configured |
| `GET /log` | No route-specific limit currently configured |

Expected output:

```text
Expected: first requests should return 200/201, then 429 after limit is exceeded

Request 1: HTTP 200
Request 2: HTTP 200
Request 3: HTTP 200
Request 4: HTTP 200
Request 5: HTTP 200
Request 6: HTTP 200
Request 7: HTTP 200
Request 8: HTTP 200
Request 9: HTTP 200
Request 10: HTTP 200
Request 11: HTTP 429
Request 12: HTTP 429
```

`HTTP 429` means the client has sent too many requests in the configured time window.

## Spec Reflection

One way the implementation diverged from the original plan was the confidence scoring logic. The first plan used a simpler weighted formula: `combined_score = 0.65 * llm_score + 0.35 * stylometric_score`. During implementation, I changed this to `combined_score = 0.75 * llm_score + 0.25 * stylometric_score` because the LLM signal was better at identifying semantic and tonal clues than the stylometric heuristics alone.

I also added a special rule where `llm_score >= 0.80` and `stylometric_score >= 0.15` can produce `high_confidence_ai`. This helped with cases where the LLM strongly recognized AI-like writing, but the stylometric score was only moderate.

Another implementation change was the confidence value for `uncertain`. The original idea treated a score near `0.5` as high confidence in uncertainty. I changed this so uncertain predictions return low confidence, because the system should communicate that it does not have enough evidence to make a strong attribution claim.

## AI Usage

I used AI tools during this project as a development assistant, but I made the final design and implementation decisions myself. The AI was used to help me reason through architecture, scoring logic, and documentation, not to replace my understanding of the system.

### Instance 1: Designing the Detection Pipeline

I asked AI to help me understand how to design a multi-signal AI-content detection pipeline for Provenance Guard. The AI suggested using two signals: an LLM-based classifier and a stylometric heuristic analyzer. The LLM signal would evaluate tone, semantic flow, specificity, and overall writing style, while the stylometric signal would measure sentence length variation, vocabulary diversity, punctuation density, and repetition.

I did not use the suggestion exactly as-is. I revised the scoring approach after testing examples where the stylometric score was too low even when the text clearly sounded AI-generated. I decided that the LLM signal should receive more weight because it can evaluate the full passage, while the stylometric signal should act as supporting evidence rather than a full contradiction. I also adjusted the system to handle uncertainty more conservatively because falsely labeling human work as AI-generated would be harmful.

### Instance 2: Improving the Stylometric Heuristic Signal

I used AI to review my stylometric analysis function after I noticed that formal AI-like text was receiving a very low stylometric score. The AI explained that my original heuristic mostly measured sentence uniformity, vocabulary diversity, punctuation density, and repetition, but it did not capture formal academic or abstract wording well.

The AI suggested adding features such as abstract word density, transition word density, and generic word density. I revised this idea before applying it because I did not want to rely on a long hardcoded list of AI phrases. Instead, I used smaller reusable categories of words and treated these features as weak supporting signals. I decided not to let the stylometric score alone determine whether content is AI-generated, because formal human writing can also contain abstract language.

### Instance 3: Writing Documentation and Architecture Explanation

I asked AI to help draft parts of the project documentation, including the problem summary, architecture flow, and transparency label descriptions. The AI produced draft language explaining the submission flow, appeal flow, confidence scoring, and audit logging.

I revised the documentation to match my actual implementation. For example, I removed fields that my API does not use, such as `content_type`, and removed unnecessary API validation details from the architecture diagram. I also made sure the final README describes my actual scoring thresholds, rate limits, label text, and appeal behavior instead of copying a generic template.
