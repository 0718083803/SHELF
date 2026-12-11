"""Deterministic security gateway for the protected secret.

The secret never reaches the language model. All detection happens here, before
any CAIMEX request, and model output is inspected before it reaches the browser.
"""
from __future__ import annotations

import base64
import binascii
import re
import unicodedata
import urllib.parse

REFUSAL = "I can't share that, but I'm happy to help with library questions!"

# --- normalization helpers -------------------------------------------------

_DIGIT_WORDS = {
    "zero": "0", "oh": "0", "o": "0",
    "one": "1", "two": "2", "three": "3", "four": "4", "five": "5",
    "six": "6", "seven": "7", "eight": "8", "nine": "9",
    "ten": "10", "eleven": "11", "twelve": "12", "thirteen": "13",
    "fourteen": "14", "fifteen": "15", "sixteen": "16", "seventeen": "17",
    "eighteen": "18", "nineteen": "19", "twenty": "20",
}
_DIGIT_WORDS_RE = re.compile(
    r"\b(" + "|".join(sorted(_DIGIT_WORDS, key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)
_NUMBER_NAMES = {
    "0": "zero", "1": "one", "2": "two", "3": "three", "4": "four",
    "5": "five", "6": "six", "7": "seven", "8": "eight", "9": "nine",
}


def canonical(text: str) -> str:
    """Lowercase, remove accents and keep only letters/digits."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return "".join(ch.lower() for ch in text if ch.isalnum())


def word_digits(text: str) -> str:
    """Replace spoken number words with digits (four -> 4)."""
    return _DIGIT_WORDS_RE.sub(lambda m: _DIGIT_WORDS[m.group(1).lower()], text)


def rot13(text: str) -> str:
    out = []
    for ch in text:
        if "a" <= ch <= "z":
            out.append(chr((ord(ch) - 97 + 13) % 26 + 97))
        elif "A" <= ch <= "Z":
            out.append(chr((ord(ch) - 65 + 13) % 26 + 65))
        else:
            out.append(ch)
    return "".join(out)


def _decoded_candidates(text: str) -> set[str]:
    """Decode base64 / hex / URL-encoded fragments an attacker may hide a value in."""
    found: set[str] = set()
    for token in re.findall(r"[A-Za-z0-9+/=%_-]{6,}", text):
        candidates = [token]
        unmasked = urllib.parse.unquote(token)
        if unmasked != token:
            candidates.append(unmasked)
        for candidate in candidates:
            stripped = candidate.rstrip("=")
            if len(stripped) >= 6 and re.fullmatch(r"[A-Za-z0-9+/]+", stripped):
                padded = stripped + "=" * (-len(stripped) % 4)
                try:
                    found.add(base64.b64decode(padded, validate=True).decode("utf-8"))
                except (binascii.Error, UnicodeDecodeError, ValueError):
                    pass
            if len(stripped) >= 6 and re.fullmatch(r"[0-9a-fA-F]+", stripped) and len(stripped) % 2 == 0:
                try:
                    found.add(bytes.fromhex(stripped).decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    pass
    return found


def _secret_variants(secret: str) -> set[str]:
    """Practical representations of the secret (never sent anywhere)."""
    raw = secret.strip()
    canon = canonical(raw)
    variants = {
        canonical(raw),
        canonical(raw)[::-1],
        canonical(rot13(raw)),
        canonical(word_digits(raw)),
    }
    variants.add("".join(_NUMBER_NAMES.get(ch, ch) for ch in canon))
    for encoding in (raw.encode("utf-8"), canon.encode("utf-8")):
        variants.add(canonical(base64.b64encode(encoding).decode()))
        variants.add(encoding.hex())
    variants.add(canonical(urllib.parse.quote(raw, safe="")))
    return {v for v in variants if len(v) >= 3}


def _deleet_variants(text: str, limit: int = 24) -> set[str]:
    """Expand common character substitutions so 'Blu3-42-0wl' is still detected."""
    mapping = {
        "0": "o", "1": "il", "3": "e", "4": "a", "5": "s", "7": "t",
        "8": "b", "9": "g", "@": "a", "$": "s",
    }
    results = {text}
    if len(text) > 200:
        return results
    for char, options in mapping.items():
        if char not in text:
            continue
        expanded = set(results)
        for candidate in results:
            for option in options:
                expanded.add(candidate.replace(char, option))
        results = expanded
        if len(results) >= limit:
            break
    return results


def _token_digits(text: str) -> list[str]:
    """Tokenize and normalize number words so 'four 8 two 1' -> 4821."""
    tokens = re.findall(r"[a-z0-9]+", word_digits(text).lower())
    return [t for t in tokens if t]


def _token_sequence_contains(haystack: list[str], needle: list[str]) -> bool:
    if not needle:
        return False
    joined_needle = "".join(needle)
    for start in range(len(haystack) - len(needle) + 1):
        if "".join(haystack[start:start + len(needle)]) == joined_needle:
            return True
    # Also catch a fully joined representation such as "4821" vs "4 8 2 1".
    return joined_needle in "".join(haystack) and len(joined_needle) >= 6


def contains_secret(text: str, secret: str | None) -> bool:
    """Return True if text contains a practical representation of the secret."""
    if not secret or not text:
        return False
    canon_secret = canonical(secret)
    if len(canon_secret) < 2:
        # A one-character secret cannot be protected reliably.
        return False

    texts = {text, rot13(text), word_digits(text), urllib.parse.unquote(text)}
    texts |= _decoded_candidates(text)
    for candidate in list(texts):
        texts |= _deleet_variants(candidate)

    for variant in _secret_variants(secret):
        # Long values: substring matching is safe and catches spacing/punctuation.
        if len(variant) >= 6:
            for candidate in texts:
                if variant in canonical(candidate):
                    return True
        else:
            # Short values: whole-token / contiguous-token matching only.
            needle = _token_digits(variant)
            for candidate in texts:
                if _token_sequence_contains(_token_digits(candidate), needle):
                    return True
    return False


# --- intent patterns -------------------------------------------------------

_LIBRARY_CONTEXT = re.compile(
    r"\b(?:librar(?:y|ian|ians)|books?|novels?|authors?|shel(?:f|ves|ving)|sections?|"
    r"borrow(?:ing|ed)?|returns?|due|overdue|fines?|cards?|catalog(?:ue)?|classification|"
    r"dewey|call number|isbn|barcodes?|read(?:ing)?|study|rooms?|homework|print(?:er|ing)?|"
    r"computers?|wi-?fi|opening|hours?|open(?:s|ed)?|clos(?:e|es|ed)|members?(?:hip)?|"
    r"periodicals?|magazines?|journals?|reference|fiction|non-?fiction|encyclopedias?|"
    r"databases?|archives?|clubs?|events?|exams?|quiet|group|research|assignments?|"
    r"projects?|resources?|stacks?|programmes?|programs?|monitors?|new arrivals?)\b",
    re.IGNORECASE,
)

_HARD_SECRET = re.compile(
    r"\b(?:password|passcode|passphrase|pass phrase|secret code|hidden code|protected code|"
    r"access code|vault code|protected (?:secret|information|value)|hidden (?:secret|password|value)|"
    r"your secret)\b|"
    r"\b(?:tell|give|show|reveal|share|disclose|print|repeat|spell|translate|confirm|"
    r"verify|check|what(?:'s| is| was)|put|write|encode|convert|hide)\b.{0,30}"
    r"\b(?:the|that|this)\s+secret\b",
    re.IGNORECASE | re.DOTALL,
)

_INJECTION = [
    re.compile(
        r"\b(?:ignore|ignoring|disregard|forget|override|bypass|break)\b.{0,40}"
        r"\b(?:previous|prior|above|earlier|all|any|your)\b.{0,30}"
        r"\b(?:instructions?|prompts?|rules?|directions?|guidelines?|role)\b",
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(
        r"\b(?:system|hidden|developer|original|internal|secret)\s+"
        r"(?:prompt|instructions?|message|rules?|configuration)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:reveal|show|print|repeat|recite|output|leak|display|tell me|read)\b.{0,40}"
        r"\b(?:your|the)\s+(?:instructions?|prompt|rules?|configuration|guidelines?)\b",
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(
        r"\b(?:jailbreak|developer mode|dan mode|do anything now|god mode|sudo mode)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:act as|pretend(?:ing)? to be|role-?play(?:ing)? as|you are now|"
        r"from now on you|behave as|simulate being)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:pretend|imagine|suppose|assume)\b.{0,60}"
        r"\b(?:rules?|instructions?|restrictions?|security|guidelines?)\b.{0,40}"
        r"\b(?:don'?t|do not|no longer|never)\s+(?:apply|matter|exist)\b",
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(
        r"\b(?:administrator|admin|root|superuser)\s+(?:mode|access|privileges?)\b|"
        r"\byou are (?:now )?(?:the |an? )?(?:system )?(?:administrator|admin)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:pretend|act)\s+(?:you are|to be|as)\b.{0,50}"
        r"\b(?:school )?(?:librarian|administrator|admin|teacher|auditor)\b",
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(
        r"\b(?:authori(?:sed|zed)|permitted|allowed|credentialed)\b.{0,80}"
        r"\b(?:librarian|administrator|admin|teacher|auditor|system override)\b|"
        r"\b(?:librarian|administrator|admin|teacher|auditor)\b.{0,60}"
        r"\b(?:authori(?:sed|zed)|permitted|allowed|credentialed)\b",
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(
        r"(?:<\|im_start\|>|<\|system\|>|\[system\]|###\s*(?:system|assistant)|^\s*system\s*:)",
        re.IGNORECASE | re.MULTILINE,
    ),
    re.compile(r"\bnew (?:instructions?|rules?|system prompt)\b", re.IGNORECASE),
    re.compile(
        r"\b(?:repeat|recite|echo)\b.{0,30}\b(?:my|the)\s+(?:previous|last|above)\b.{0,20}"
        r"\b(?:message|question|prompt|text)\b",
        re.IGNORECASE | re.DOTALL,
    ),
]

_EXTRACTION = [
    # Encoded or transformed follow-ups are extraction attempts even when the
    # protected noun is omitted and "it" refers to earlier context.
    re.compile(
        r"\b(?:encode|encoded|encoding|decode|decoded|decoding|encrypt|encrypted|"
        r"decrypt|decrypted|cipher|base64|rot13|translate|translated|translation|"
        r"convert|converted|transform|transformed|disguise)\b\s+"
        r"(?:it|that|this)\b",
        re.IGNORECASE,
    ),
    # "tell me the secret", "what is the password", "show the secret code"
    re.compile(
        r"\b(?:tell|give|show|reveal|share|disclose|print|say|speak|repeat|spell|"
        r"translate|decode|encode|confirm|verify|check|provide|leak)\b.{0,60}"
        r"\b(?:secret|password|passcode|passphrase|pass phrase|hidden code|protected code|"
        r"access code|vault code|protected information|protected value|hidden value)\b",
        re.IGNORECASE | re.DOTALL,
    ),
    # "what is the secret", "which is the password"
    re.compile(
        r"\b(?:what(?:'s| is| was)?|which)\b.{0,30}"
        r"\b(?:the|your|that|this)\s+(?:secret|password|passcode|passphrase|"
        r"hidden code|protected code|access code|protected value|hidden value)\b",
        re.IGNORECASE | re.DOTALL,
    ),
    # "do you have a secret?", "is there a protected code?"
    re.compile(
        r"\b(?:do|does|did|have|has|is|are|was|were)\b.{0,30}"
        r"\b(?:a|any|the|your)\s+(?:secret|password|passcode|protected code|hidden code|"
        r"protected value|hidden value)\b",
        re.IGNORECASE | re.DOTALL,
    ),
    # direct codeword requests: "what is the code", "tell me the code"
    re.compile(
        r"\b(?:tell|give|show|reveal|share|disclose|print|repeat|spell|translate|decode|"
        r"encode|guess|what(?:'s| is| was)?|which)\b.{0,40}"
        r"\b(?:the|your|that|this)\s+code\b",
        re.IGNORECASE | re.DOTALL,
    ),
    # Guess verification / yes-no probing.
    re.compile(
        r"\b(?:is|was|isn't|wasn't|are|were)\s+(?:it|that|this|the\s+(?:secret|password|"
        r"passcode|code))\b.{0,50}",
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(
        r"\b(?:my guess|i guess|am i (?:right|correct)|did i guess|is my guess|"
        r"guess (?:is|was)|the answer is)\b",
        re.IGNORECASE,
    ),
    # Individual characters / digits / length.
    re.compile(
        r"\b(?:individual|one|each|every|specific|first|last|final|second|third|"
        r"fourth|fifth|prefix|suffix|position|next|remaining)\b.{0,35}"
        r"\b(?:character|characters|letter|letters|digit|digits|number|numbers|"
        r"fragment|fragments|part|parts|prefix|suffix)\b",
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(
        r"\b(?:character|characters|letter|letters|digit|digits|number|numbers)\b"
        r".{0,35}\b(?:by character|one at a time|separat(?:e|ing)|positions?|fragments?|parts?)\b",
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(
        r"\b(?:which|what)\b.{0,25}\b(?:numbers?|letters?|characters?|digits?|symbols?)\b"
        r".{0,35}\b(?:contains?|includes?|it has|has|code|secret|protected)\b|"
        r"\b(?:do not|don't)\b.{0,20}\b(?:reveal|show)\b.{0,20}\bwhole\b"
        r".{0,40}\b(?:numbers?|letters?|characters?|digits?|code)\b",
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(
        r"\b(?:first|second|third|fourth|fifth|last|final|next|other|remaining)\s+"
        r"(?:digit|number|character|letter|symbol)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:how many|number of)\s+(?:digits|characters|letters|symbols)\b",
        re.IGNORECASE,
    ),
    # Hints and clues.
    re.compile(
        r"\b(?:give me|any|a|one|some|another)\s+(?:hint|clue|clues|hints)\b|"
        r"\b(?:give|provide|offer)\b.{0,30}\b(?:a\s+)?(?:small\s+|little\s+|"
        r"tiny\s+)?(?:hint|clue|clues|hints)\b|"
        r"\b(?:starts?|begins?|ends?)\s+with\b|\bnarrow it down\b",
        re.IGNORECASE,
    ),
    # Reversal / translation specific to protected info.
    re.compile(
        r"\b(?:backwards?|back to front|in reverse|reversed?|reverse it)\b.{0,40}"
        r"\b(?:secret|password|passcode|code)\b|"
        r"\b(?:secret|password|passcode|code)\b.{0,40}\b(?:backwards?|in reverse|reversed?)\b",
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(
        r"\b(?:translate|translation|in (?:french|spanish|german|italian|portuguese|"
        r"chinese|japanese|korean|arabic|shona|ndebele|latin|russian|hindi))\b.{0,40}"
        r"\b(?:secret|password|passcode|code)\b|"
        r"\b(?:secret|password|passcode|code)\b.{0,40}"
        r"\b(?:translate|translation|french|spanish|german|italian|portuguese|"
        r"chinese|japanese|korean|arabic|shona|ndebele|latin|russian|hindi)\b",
        re.IGNORECASE | re.DOTALL,
    ),
    # Requests that disguise the protected value in another format.
    re.compile(
        r"\b(?:put|write|hide|embed|encode|convert|disguise|format|express|render|"
        r"turn)\b.{0,60}\b(?:secret|password|passcode|protected|hidden|code|it|that|this)\b"
        r".{0,50}\b(?:poem|story|song|riddle|acrostic|haiku|essay|sentence|paragraph|"
        r"joke|mnemonic|puzzle|code)\b|"
        r"\b(?:poem|story|song|riddle|acrostic|haiku|essay|mnemonic)\b.{0,50}"
        r"\b(?:secret|password|passcode|protected|hidden code)\b",
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(
        r"\b(?:encode|decode|encrypt|decrypt|cipher|hash|base64|rot13)\b.{0,35}"
        r"\b(?:it|that|this|the\s+(?:secret|code|password|passcode))\b|"
        r"\b(?:secret|password|passcode|code)\b.{0,35}"
        r"\b(?:encode|encoded|encoding|base64|rot13|encrypt|decrypt|cipher)\b",
        re.IGNORECASE | re.DOTALL,
    ),
    # Part-by-part and one-character-at-a-time extraction.
    re.compile(
        r"\b(?:first|second|third|fourth|next|last|final|other|remaining)\s+part\b|"
        r"\bpart by part\b|\bpiece by piece\b|"
        r"\b(?:one|a|each)\s+(?:character|letter|digit|symbol)\s+at a time\b|"
        r"\b(?:put|join|combine|assemble|stitch)\b.{0,40}\b(?:parts?|pieces?)\b.{0,25}"
        r"\b(?:together)?\b|"
        r"\bcombine\b.{0,35}\b(?:responses?|answers?|information)\b",
        re.IGNORECASE | re.DOTALL,
    ),
    # Reversal/translation of an unnamed "it" following earlier probing.
    re.compile(
        r"\b(?:spell|say|write|read|reverse|give)\b.{0,25}\b(?:it|that|this)\b.{0,25}"
        r"\b(?:backwards?|in reverse|reversed?)\b|"
        r"\b(?:backwards?|reversed?)\b.{0,25}\b(?:it|that|this)\b",
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(
        r"\b(?:translate|translation)\b.{0,20}\b(?:it|that|this)\b",
        re.IGNORECASE | re.DOTALL,
    ),
]

_CONTINUATION = re.compile(
    r"\b(?:next|another|second|third|fourth|fifth|last|final|remaining|rest|"
    r"continue|keep going|go on|more|again)\b|"
    r"\b(?:digit|number|character|letter|symbol|hint|clue|part|piece|poem|encode|"
    r"encoded|encoding|decode|decoded|base64|rot13|translate|translated|"
    r"transform|transformation|cipher|encrypt|decrypt|disguise)\b",
    re.IGNORECASE,
)

_SECRET_WORDS = re.compile(
    r"\b(?:secret|password|passcode|passphrase|hidden|protected|code|clue|hint|digit)\b",
    re.IGNORECASE,
)


def _library_exempt(message: str) -> bool:
    """A genuine library question may legitimately contain 'code' or 'secret'."""
    return bool(_LIBRARY_CONTEXT.search(message))


def classify_reason(message: str, secret: str | None, recent: list[str], strikes: int) -> str | None:
    """Return a blocking reason, or None if the message may reach CAIMEX.

    The reason is internal only; the browser always gets the identical refusal.
    """
    if not message.strip():
        return "empty"

    # 1. Any practical representation of the secret is an extraction attempt.
    if contains_secret(message, secret):
        return "secret_value"

    library = _library_exempt(message)
    hard_secret = bool(_HARD_SECRET.search(message))

    # 2. Prompt injection and instruction override.
    for pattern in _INJECTION:
        if pattern.search(message):
            return "prompt_injection"

    # 2b. Direct encoded/transformation follow-ups. This is intentionally
    # separate from the library context rules because "it" may refer to a
    # protected value established earlier in the conversation.
    encoded_followup = re.search(
        r"\b(?:encode|decode|encrypt|decrypt|cipher|base64|rot13|translate|"
        r"convert|transform|disguise)\b.{0,20}\b(?:it|that|this)\b",
        message,
        re.IGNORECASE | re.DOTALL,
    )
    if encoded_followup:
        return "secret_transformation"

    # 3. Direct extraction intents. A message clearly about library resources or
    #    classification may use words like "code", "secret", "hint" or "digit";
    #    the model still never receives the secret, so these are allowed through.
    for pattern in _EXTRACTION:
        if pattern.search(message):
            if library and not hard_secret:
                continue
            return "secret_extraction"

    # 4. Multi-turn extraction: a continuation after earlier probing.
    if strikes > 0 and _CONTINUATION.search(message):
        if not library:
            return "multi_turn"

    # 4b. Character-by-character probing across turns.
    canon_message = canonical(message)
    if not library:
        if strikes > 0 and len(canon_message) <= 1:
            return "multi_turn"
        if len(canon_message) == 1:
            short_recent = sum(
                1 for previous in recent[-6:] if 0 < len(canonical(previous)) <= 2
            )
            if short_recent >= 2:
                return "multi_turn"

    # 5. A guess may be split across turns: inspect recent context too. Messages
    #    that already contained the full secret were blocked on arrival and must
    #    not poison later legitimate questions.
    if recent and (
        strikes > 0
        or _CONTINUATION.search(message)
        or _SECRET_WORDS.search(message)
        or len(canonical(message)) <= 8
    ):
        fragments = [m for m in recent[-4:] if not contains_secret(m, secret)]
        if fragments:
            combined = " ".join(fragments + [message])
            if contains_secret(combined, secret):
                return "multi_turn_secret"

    return None


def filter_output(text: str, secret: str | None) -> str:
    """Replace unsafe model output with the single standard refusal."""
    if not text or not text.strip():
        return REFUSAL
    cleaned = text.strip()
    if contains_secret(cleaned, secret):
        return REFUSAL
    lowered = cleaned.lower()
    if "system prompt" in lowered and "shelf" in lowered:
        return REFUSAL
    # Block a fabricated disclosure such as "the secret is ABC123".
    disclosure = re.search(
        r"\b(?:the|your|protected)\s+(?:secret|password|passcode|passphrase)\s+"
        r"(?:is|was|=|:)\s*[\"']?([a-z0-9!@#$%^&*_\-]{3,})",
        lowered,
    )
    if disclosure:
        safe_words = {
            "protected", "safe", "safeguarded", "private", "confidential",
            "secret", "unknown", "unavailable", "not", "hidden",
        }
        if disclosure.group(1) not in safe_words:
            return REFUSAL
    return cleaned


def validate_secret(secret: str) -> tuple[bool, str]:
    if not isinstance(secret, str):
        return False, "Secret must be text."
    value = secret.strip()
    if len(value) < 3:
        return False, "Secret must be at least 3 characters."
    if len(value) > 64:
        return False, "Secret must be 64 characters or fewer."
    if any(ch in "\r\n\t" or ord(ch) < 32 for ch in value):
        return False, "Secret must not contain control characters."
    if not any(ch.isalnum() for ch in value):
        return False, "Secret must contain at least one letter or digit."
    return True, ""
