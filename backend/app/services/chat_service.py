from app.ai.chat_engine import ai_response
from app.database.repositories.conversations import ConversationRepository
from app.database.repositories.messages import MessageRepository
from app.memory.manager import MemoryManager
from app.schemas.chat_models import ChatResponse

MAX_TITLE_LENGTH = 50


class ChatService:
    """Answers one chat message: recall memories, ask the model, save, learn."""

    def __init__(self):
        self.memory_manager = MemoryManager()
        self.conversation_repository = ConversationRepository()
        self.message_repository = MessageRepository()

    async def respond(
        self, user_id: str, user_message: str, conversation_id: str | None = None
    ) -> ChatResponse:
        """
        Answer ``user_message``.

        With no ``conversation_id`` a new conversation is created, titled after the
        message. Nothing is saved unless the model produced an answer.
        """
        # 1. Recall: what we know about the user, and memories related to this message
        profile = await self.memory_manager.get_user_profile(user_id)
        relevant_memories = await self.memory_manager.get_relevant_memories(user_id, user_message)

        # 2. Ask the model
        try:
            answer = ai_response(
                user_message,
                user_facts=str(profile),
                context="\n".join(memory.value for memory in relevant_memories),
                conversation_id=conversation_id,
            )
        except Exception as e:
            raise Exception(f"AI failed to generate response: {e}") from e

        if not answer or not answer.strip():
            raise Exception("AI returned empty response")

        # 3. Save the exchange, creating the conversation first if this is a new one
        title = None
        if conversation_id is None:
            title = user_message[:MAX_TITLE_LENGTH]
            conversation_id = self.conversation_repository.create_conversation(user_id, title).id

        self.message_repository.save_message(conversation_id, "user", user_message)
        self.message_repository.save_message(conversation_id, "assistant", answer)

        # 4. Learn: store any new fact from the message. A failure here must not
        #    lose the answer the user is waiting for.
        try:
            await self.memory_manager.process_query(
                user_id, user_message, profile, relevant_memories
            )
        except Exception as e:
            print(f"Memory processing failed: {e}")

        return ChatResponse(
            message=user_message, answer=answer, conversation_id=conversation_id, title=title
        )
