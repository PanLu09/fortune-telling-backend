from openai.types.chat import ChatCompletionMessageToolCall
from sqlalchemy import create_engine, Column, Integer, String, Text, ForeignKey, Boolean, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, sessionmaker
import json
from typing import List, Dict, Optional, Any
from datetime import datetime
from typing import List, Dict, Optional, Any, Generator
from config import load_config

Base = declarative_base()


class Conversation(Base):
    """Model representing a complete conversation in ShareGPT format"""
    __tablename__ = 'conversations'

    id = Column(Integer, primary_key=True)
    system = Column(Text, nullable=True)  # Optional system prompt
    tools = Column(Text, nullable=True)  # Optional tool description
    created_at = Column(String(50), default=datetime.now().isoformat)

    # Relationship to messages
    messages = relationship("Message", back_populates="conversation",
                            cascade="all, delete-orphan", order_by="Message.id")

    def to_sharegpt_format(self) -> Dict:
        """Convert the conversation to ShareGPT format"""
        result = {
            "conversations": [message.to_dict() for message in self.messages]
        }

        # Add optional fields if they exist
        if self.system:
            result["system"] = self.system

        if self.tools:
            result["tools"] = self.tools

        return result


class Message(Base):
    """Model representing a single message in a conversation"""
    __tablename__ = 'messages'

    id = Column(Integer, primary_key=True)
    conversation_id = Column(Integer, ForeignKey('conversations.id'))
    from_role = Column(String(50), nullable=False)  # 'human', 'gpt', or 'tool'
    value = Column(Text, nullable=False)  # The message content
    tool_calls = Column(Text, nullable=True)  # JSON string for tool calls
    tool_call_id = Column(String(100), nullable=True)  # For tool responses

    # Relationship to parent conversation
    conversation = relationship("Conversation", back_populates="messages")

    def to_dict(self) -> Dict:
        """Convert the message to a dictionary format for ShareGPT"""
        result = {
            "from": self.from_role,
            "value": self.value
        }
        
        # Add tool_calls if present
        if self.tool_calls:
            try:
                result["tool_calls"] = json.loads(self.tool_calls)
            except:
                # Fallback if JSON parsing fails
                result["tool_calls"] = self.tool_calls
                
        # Add tool_call_id if this is a tool response
        if self.tool_call_id:
            result["tool_call_id"] = self.tool_call_id
            
        return result


class ShareGPTStorage:
    """Manager class for handling ShareGPT data storage"""

    def __init__(self, cfg=load_config()):
        """Initialize the storage with a database connection"""
        self.config = cfg
        self.engine = create_engine(cfg.db_url)
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine)

    def create_conversation(self, data: Dict) -> int:
        """
        Create a new conversation from ShareGPT format data

        Args:
            data: A dictionary in ShareGPT format

        Returns:
            int: ID of the created conversation
        """
        session = self.Session()

        try:
            # Create new conversation
            new_conversation = Conversation(
                system=data.get("system"),
                tools=data.get("tools")
            )

            session.add(new_conversation)
            session.flush()  # To get the ID

            # Add messages
            for msg_data in data.get("conversations", []):
                # Create message with basic fields
                message = Message(
                    conversation_id=new_conversation.id,
                    from_role=msg_data["from"],
                    value=msg_data["value"]
                )

                # fit the sharegpt format
                if message.from_role == "tool":
                    message.from_role = "observation"

                # Add tool_calls if present
                if "tool_calls" in msg_data:
                    if type(msg_data["tool_calls"][0]) is ChatCompletionMessageToolCall:
                        message.tool_calls = json.dumps([i.dict() for i in msg_data["tool_calls"]])
                    else:
                        message.tool_calls = json.dumps(msg_data["tool_calls"])
                    message.value = message.tool_calls
                    message.from_role = "function_call"

                # Add tool_call_id if this is a tool response
                if "tool_call_id" in msg_data:
                    message.tool_call_id = msg_data["tool_call_id"]
                    
                session.add(message)

            session.commit()
            return new_conversation.id

        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()

    def get_conversation(self, conversation_id: int) -> Optional[Dict]:
        """
        Retrieve a conversation in ShareGPT format

        Args:
            conversation_id: ID of the conversation to retrieve

        Returns:
            Optional[Dict]: Conversation in ShareGPT format, or None if not found
        """
        session = self.Session()

        try:
            conversation = session.query(Conversation).filter_by(id=conversation_id).first()

            if conversation:
                return conversation.to_sharegpt_format()
            return None

        finally:
            session.close()

    def list_conversations(self, limit: int = 100, offset: int = 0) -> List[Dict]:
        """
        List conversations in ShareGPT format

        Args:
            limit: Maximum number of conversations to return
            offset: Number of conversations to skip

        Returns:
            List[Dict]: List of conversations in ShareGPT format
        """
        session = self.Session()

        try:
            conversations = session.query(Conversation).order_by(
                Conversation.id.desc()
            ).limit(limit).offset(offset).all()

            return [conv.to_sharegpt_format() for conv in conversations]

        finally:
            session.close()

    def delete_conversation(self, conversation_id: int) -> bool:
        """
        Delete a conversation

        Args:
            conversation_id: ID of the conversation to delete

        Returns:
            bool: True if deleted, False if not found
        """
        session = self.Session()

        try:
            conversation = session.query(Conversation).filter_by(id=conversation_id).first()

            if conversation:
                session.delete(conversation)
                session.commit()
                return True
            return False

        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()

    def export_all_conversations(self, file_path: str) -> int:
        """
        Export all conversations to a JSON file in ShareGPT format

        Args:
            file_path: Path to the output JSON file

        Returns:
            int: Number of conversations exported
        """
        all_conversations = self.list_conversations(limit=10000)  # Arbitrary large limit

        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(all_conversations, f, ensure_ascii=False, indent=2)

        return len(all_conversations)