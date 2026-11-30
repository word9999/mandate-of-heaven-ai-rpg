"""Claude API로 서술과 선택지 5개를 받아온다.

한 턴에 한 번만 부른다: 엔진이 정한 결과 + 다음 행동 후보 → 본문 + 선택지 5개.
"""

import json

try:
    import anthropic  # AI 서술을 쓸 때만 필요 (pip install anthropic)
except ImportError:  # 키 없이 기본 문장으로 할 때는 없어도 게임이 켜진다
    anthropic = None

import settings
from narrator.prompts import SYSTEM_PROMPT


class NarratorError(Exception):
    def __init__(self, message, kind="error"):
        super().__init__(message)
        self.kind = kind


def _schema(candidate_ids):
    return {
        "type": "object",
        "properties": {
            "narration": {"type": "string"},
            "choices": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string", "enum": candidate_ids},
                        "text": {"type": "string"},
                    },
                    "required": ["id", "text"],
                    "additionalProperties": False,
                },
            },
        },
        "required": ["narration", "choices"],
        "additionalProperties": False,
    }


def _usage_dict(u):
    return {
        "input_tokens": getattr(u, "input_tokens", 0) or 0,
        "output_tokens": getattr(u, "output_tokens", 0) or 0,
        "cache_read_input_tokens": getattr(u, "cache_read_input_tokens", 0) or 0,
        "cache_creation_input_tokens": getattr(u, "cache_creation_input_tokens", 0) or 0,
    }


CHEAP_MODEL = "claude-haiku-5-5"


def _client(api_key):
    if anthropic is None:
        raise NarratorError("AI 서술을 쓰려면 anthropic 패키지가 필요해요 (명령: pip install anthropic).", "no_pkg")
    return anthropic.Anthropic(api_key=api_key, timeout=90.0, max_retries=2)


def narrate(scene_text, candidate_ids, simple=False):
    """returns (narration, [{"id","text"}...], cost_krw)
    simple=True이고 설정에서 '섞어 쓰기'가 켜져 있으면, 비싼 모델 대신 Haiku로 쓴다 (사람이 나오지 않는 단순한 장면)."""
    s = settings.load_settings()
    if not s["api_key"]:
        raise NarratorError("API 키가 없습니다.", "no_key")
    client = _client(s["api_key"])
    model = s["model"]
    if simple and s.get("mix_cheap", True) and model != CHEAP_MODEL:
        model = CHEAP_MODEL
    params = dict(
        model=model,
        max_tokens=4000,
        system=[{"type": "text", "text": SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": scene_text}],
        output_config={"effort": s["effort"], "format": {"type": "json_schema", "schema": _schema(candidate_ids)}},
    )
    try:
        if model in ("claude-sonnet-5-5", "claude-opus-5-5"):
            # 서버 측 대체 모델: 안전 판정으로 거절되면 같은 요청을 다른 모델로 다시 시도한다.
            try:
                resp = client.beta.messages.create(betas=["server-side-fallback-2026-07-01"], fallbacks="default", **params)
            except anthropic.BadRequestError:
                resp = client.messages.create(**params)
        else:
            resp = client.messages.create(**params)
    except anthropic.AuthenticationError:
        raise NarratorError("API 키가 올바르지 않아요. 설정에서 키를 확인해 주세요.", "auth")
    except anthropic.PermissionDeniedError:
        raise NarratorError("이 API 키로는 해당 모델을 쓸 수 없어요.", "auth")
    except anthropic.RateLimitError:
        raise NarratorError("요청이 너무 많아요. 잠시 뒤 다시 시도해 주세요.", "rate")
    except anthropic.APIConnectionError:
        raise NarratorError("인터넷 연결을 확인해 주세요.", "network")
    except anthropic.APIStatusError as e:
        raise NarratorError(f"AI 서버 오류({e.status_code})가 났어요.", "server")

    cost = settings.record_usage(getattr(resp, "model", model), _usage_dict(resp.usage))
    if resp.stop_reason == "refusal":
        raise NarratorError("AI가 이 장면의 서술을 거절했어요.", "refusal")
    text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        raise NarratorError("AI 응답을 읽지 못했어요.", "parse")
    return data.get("narration", ""), data.get("choices", []), cost


def ask_json(system, user, schema, max_tokens=2500):
    """역사 연출가처럼 정해진 꼴(JSON)로 답을 받는 호출. returns (dict, cost_krw)"""
    s = settings.load_settings()
    if not s["api_key"]:
        raise NarratorError("API 키가 없습니다.", "no_key")
    if settings.usage_status()["blocked"]:
        raise NarratorError("오늘 AI 사용 한도를 넘었어요.", "limit")
    client = _client(s["api_key"])
    params = dict(model=s["model"], max_tokens=max_tokens,
                  system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
                  messages=[{"role": "user", "content": user}],
                  output_config={"effort": s["effort"], "format": {"type": "json_schema", "schema": schema}})
    try:
        resp = client.messages.create(**params)
    except anthropic.APIError as e:
        raise NarratorError(f"AI 호출 실패: {e.__class__.__name__}", "server")
    cost = settings.record_usage(getattr(resp, "model", s["model"]), _usage_dict(resp.usage))
    if resp.stop_reason == "refusal":
        raise NarratorError("AI가 거절했어요.", "refusal")
    text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
    try:
        return json.loads(text), cost
    except json.JSONDecodeError:
        raise NarratorError("AI 응답을 읽지 못했어요.", "parse")
