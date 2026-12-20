from app.ai.chat_engine import classify_fact_structured
from app.schemas.memory import MemoryClassificationResult


class MemoryClassifier:
    """
    Asks the model whether a user message contains a fact worth remembering, and
    if so its category, importance, key and value.

    The instructions for the model live in the Langfuse prompt ``MemoryFactClassifier``.
    """

    async def classify_fact(self, user_message: str, old_facts: str) -> MemoryClassificationResult:
        """
        Args:
            user_message: What the user said.
            old_facts: What we already know about the user, as text, for context.
        """
        response = classify_fact_structured(user_message, old_facts)
        print(
            f"[CLASSIFIER] category={response.category}, key={response.key}, "
            f"value={response.value}, should_store={response.should_store}"
        )

        # A fact without a key or a value cannot be stored, whatever the model says.
        if not (response.should_store and response.key and response.value):
            return MemoryClassificationResult(
                category="ephemeral",
                importance=0,
                key="",
                value="",
                should_store=False,
                reason=response.reason,
            )

        return MemoryClassificationResult(
            category=response.category,
            importance=response.importance,
            key=response.key,
            value=response.value,
            should_store=True,
            reason=response.reason,
        )
