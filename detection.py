import json
import os
import re
import string

from dotenv import load_dotenv
from groq import Groq


LABELS = {
    "high_confidence_ai": "This content appears likely AI-generated based on multiple review signals. AI detection is not perfect, and the creator may appeal this classification.",
    "high_confidence_human": "This content appears likely human-written based on multiple review signals. AI detection is not perfect, so this label should be understood as a confidence-based assessment, not proof.",
    "uncertain": "We do not have enough confidence to determine whether this content was human-written or AI-generated. No attribution claim is being made.",
}

def _clamp(value, minimum=0, maximum=1):
    return max(minimum, min(value, maximum))


def signal_2_stylometric_analysis(content_text):
    sentences = [
        sentence.strip()
        for sentence in re.split(r"[.!?]+", content_text)
        if sentence.strip()
    ]

    words = re.findall(r"\b[\w']+\b", content_text.lower())

    sentence_lengths = [
        len(re.findall(r"\b[\w']+\b", sentence.lower()))
        for sentence in sentences
    ]

    word_count = len(words)
    sentence_count = len(sentence_lengths)
    unique_word_count = len(set(words))
    character_count = len(content_text)
    punctuation_count = sum(1 for char in content_text if char in string.punctuation)

    average_sentence_length = (
        sum(sentence_lengths) / sentence_count if sentence_count else 0
    )

    sentence_length_variance = (
        sum((length - average_sentence_length) ** 2 for length in sentence_lengths)
        / sentence_count
        if sentence_count
        else 0
    )

    vocabulary_diversity = unique_word_count / word_count if word_count else 0

    punctuation_density = punctuation_count / character_count if character_count else 0

    repetition_rate = 1 - vocabulary_diversity if word_count else 0

    formal_abstract_words = {
    "relationship", "relationships", "implication", "implications",
    "consequence", "consequences", "framework", "paradigm",
    "stakeholder", "stakeholders", "deployment", "responsible",
    "essential", "significant", "fundamental", "transformative",
    "strategic", "holistic", "complex", "robust", "meaningful",
    "impactful", "various", "numerous", "modern", "broader",
    "literature", "studied", "extensively", "analysis",
    "analyze", "examined", "evidence", "theoretical",
    "empirical", "conceptual", "phenomenon", "context",
    "perspective", "approach", "methodology",
    "monetary", "policy", "asset", "inflation", "central",
    "banks", "mandate", "stability", "interest", "rates",
    "equity", "valuation", "valuations", "prolonged",
    "unintended", "tension"
    }

    formal_phrase_patterns = [
        "it is important to note",
        "has been extensively studied",
        "it is equally essential",
        "fundamental tension",
        "unintended consequences",
        "responsible deployment",
        "various sectors",
        "modern society",
        "transformative paradigm shift"
    ]

    abstract_words = {
        "transformative", "paradigm", "implications", "stakeholders",
        "sectors", "deployment", "responsible", "essential",
        "numerous", "collaborate", "society", "ethical",
        "innovation", "innovative", "impactful", "meaningful",
        "landscape", "framework", "strategic", "holistic"
    }

    transition_words = {
        "furthermore", "moreover", "additionally", "therefore",
        "however", "overall", "ultimately", "notably",
        "consequently", "similarly"
    }

    generic_words = {
        "important", "essential", "crucial", "significant",
        "various", "numerous", "modern", "effective",
        "valuable", "beneficial", "complex", "robust"
    }

    formal_abstract_word_count = sum(1 for word in words if word in formal_abstract_words)

    formal_abstract_density = (
        formal_abstract_word_count / word_count if word_count else 0
    )

    formal_abstract_score = _clamp(formal_abstract_density / 0.18)

    lower_text = content_text.lower()
    formal_phrase_count = sum(
        1 for phrase in formal_phrase_patterns if phrase in lower_text
    )

    formal_phrase_score = _clamp(formal_phrase_count / 3)

    abstract_word_count = sum(1 for word in words if word in abstract_words)
    transition_word_count = sum(1 for word in words if word in transition_words)
    generic_word_count = sum(1 for word in words if word in generic_words)

    abstract_density = abstract_word_count / word_count if word_count else 0
    transition_density = transition_word_count / sentence_count if sentence_count else 0
    generic_density = generic_word_count / word_count if word_count else 0

    uniform_sentence_score = 1 - _clamp(sentence_length_variance / 40)
    vocabulary_score = 1 - _clamp(vocabulary_diversity)
    punctuation_score = _clamp(punctuation_density / 0.08)
    repetition_score = _clamp(repetition_rate)

    abstract_score = _clamp(abstract_density / 0.12)
    transition_score = _clamp(transition_density / 0.50)
    generic_score = _clamp(generic_density / 0.10)

    stylometric_score = _clamp(
        (0.25 * uniform_sentence_score)
        + (0.15 * vocabulary_score)
        + (0.10 * punctuation_score)
        + (0.15 * repetition_score)
        + (0.15 * abstract_score)
        + (0.10 * transition_score)
        + (0.10 * generic_score)
        + (0.20 * formal_abstract_score)
        + (0.20 * formal_phrase_score)
    )

    return {
        "stylometric_score": round(stylometric_score, 3),
        "features": {
            "word_count": word_count,
            "sentence_count": sentence_count,
            "average_sentence_length": round(average_sentence_length, 2),
            "sentence_length_variance": round(sentence_length_variance, 2),
            "vocabulary_diversity": round(vocabulary_diversity, 3),
            "punctuation_density": round(punctuation_density, 3),
            "repetition_rate": round(repetition_rate, 3),
            "abstract_density": round(abstract_density, 3),
            "transition_density": round(transition_density, 3),
            "generic_density": round(generic_density, 3),
        }
    }


def signal_1_llm_classification(content_text):
    load_dotenv()

    api_key = os.environ.get("GROQ_API_KEY")
    model = "llama-3.3-70b-versatile"

    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not configured.")

    client = Groq(api_key=api_key)

    prompt = f"""
Does this text appear more likely human-written, AI-generated, or uncertain?

Return only valid JSON in this exact format:
{{
  "llm_score": 0.0,
  "reason": "short explanation"
}}

Scoring guide:
- 0.0 means strongly human-written
- 1.0 means strongly AI-generated
- 0.5 means uncertain

Consider tone, coherence, generic phrasing, over-polished writing, and semantic patterns.

Text:
{content_text}
"""

    response = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "system",
                "content": "You are a careful text provenance classifier.",
            },
            {
                "role": "user",
                "content": prompt,
            },
        ],
        temperature=0,
    )

    raw_content = response.choices[0].message.content
    result = json.loads(raw_content)
    llm_score = float(result["llm_score"])

    if llm_score < 0 or llm_score > 1:
        raise ValueError("llm_score must be between 0 and 1.")

    return {
        "llm_score": llm_score,
        "reason": result.get("reason", ""),
    }


def combine_scores(llm_score, stylometric_score):
    combined_score = (0.75 * llm_score) + (0.25 * stylometric_score)

    if llm_score >= 0.80 and stylometric_score >= 0.15:
        classification = "high_confidence_ai"
        confidence = max(combined_score, 0.75)

    elif combined_score >= 0.75:
        classification = "high_confidence_ai"
        confidence = combined_score

    elif combined_score <= 0.25:
        classification = "high_confidence_human"
        confidence = 1 - combined_score

    else:
        classification = "uncertain"
        confidence = abs(combined_score - 0.5)

    return {
        "classification": classification,
        "confidence": round(confidence, 2),
        "combined_score": round(combined_score, 3)
    }


def run_detection_pipeline(content_text):
    signal_1_result = signal_1_llm_classification(content_text)
    signal_2_result = signal_2_stylometric_analysis(content_text)

    llm_score = signal_1_result["llm_score"]
    stylometric_score = signal_2_result["stylometric_score"]
    classsification_result = combine_scores(llm_score, stylometric_score)

    return {
        "classification": classsification_result["classification"],
        "confidence": classsification_result["confidence"],
        "label": LABELS[classsification_result["classification"]],
        "signals": {
            "llm_score": llm_score,
            "llm_reason": signal_1_result.get("reason", ""),
            "stylometric_score": stylometric_score,
            "stylometric_features": signal_2_result["features"],
        },
    }


def main():
    sample_text = (
        """
    I've been thinking a lot about remote work lately. There are genuine tradeoffs — 
    flexibility and no commute on one side, isolation and blurred work-life boundaries 
    on the other. Studies show productivity varies widely by individual and role type.
        """
    )

    result = run_detection_pipeline(sample_text)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
