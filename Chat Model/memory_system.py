"""
Memory System - Phase 9: Persistent Memory
Three-level memory architecture:
1. Working Memory - LangGraph state (current conversation)
2. Project Memory - PostgreSQL (projects, designs, versions, history)
3. Semantic Memory - Qdrant Vector DB (solutions, patterns, knowledge)
"""

import os
import json
import uuid
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
from pathlib import Path
import sqlalchemy as sa
from sqlalchemy import create_engine, Column, String, Text, DateTime, Integer, Float, Boolean, ForeignKey, JSON, Index
from sqlalchemy.orm import declarative_base, sessionmaker, relationship, Session
from sqlalchemy.pool import StaticPool
import hashlib


# ============================================================
# POSTGRESQL MODELS (Project Memory)
# ============================================================

Base = declarative_base()


class Project(Base):
    """Project container for designs and conversations."""
    __tablename__ = 'projects'
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(255), nullable=False)
    description = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    owner = Column(String(255))
    project_metadata = Column(JSON, default={})
    
    designs = relationship("Design", back_populates="project", cascade="all, delete-orphan")
    conversations = relationship("Conversation", back_populates="project", cascade="all, delete-orphan")


class Design(Base):
    """A CAD design with version history."""
    __tablename__ = 'designs'
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id = Column(String(36), ForeignKey('projects.id'), nullable=False)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    part_type = Column(String(100))
    current_version = Column(Integer, default=1)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    design_metadata = Column(JSON, default={})
    
    project = relationship("Project", back_populates="designs")
    versions = relationship("DesignVersion", back_populates="design", cascade="all, delete-orphan")
    requirements = relationship("DesignRequirements", back_populates="design", cascade="all, delete-orphan")


class DesignVersion(Base):
    """A specific version of a design."""
    __tablename__ = 'design_versions'
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    design_id = Column(String(36), ForeignKey('designs.id'), nullable=False)
    version_number = Column(Integer, nullable=False)
    requirements_snapshot = Column(JSON)
    cad_commands = Column(JSON)
    freecad_file_path = Column(String(512))
    step_file_path = Column(String(512))
    stl_file_path = Column(String(512))
    geometry_validation = Column(JSON)
    created_at = Column(DateTime, default=datetime.utcnow)
    created_by = Column(String(255))
    feedback_rating = Column(Integer)  # 1-5
    feedback_notes = Column(Text)
    
    design = relationship("Design", back_populates="versions")
    
    __table_args__ = (
        Index('ix_design_version', 'design_id', 'version_number', unique=True),
    )


class DesignRequirements(Base):
    """Structured requirements for a design."""
    __tablename__ = 'design_requirements'
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    design_id = Column(String(36), ForeignKey('designs.id'), nullable=False)
    part_type = Column(String(100))
    dimensions = Column(JSON)
    holes = Column(JSON)
    features = Column(JSON)
    material = Column(String(100))
    manufacturing = Column(String(100))
    tolerances = Column(JSON)
    load_requirements = Column(JSON)
    assembly_constraints = Column(JSON)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    design = relationship("Design", back_populates="requirements")


class Conversation(Base):
    """A conversation session within a project."""
    __tablename__ = 'conversations'
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id = Column(String(36), ForeignKey('projects.id'), nullable=False)
    thread_id = Column(String(36), unique=True, nullable=False)
    title = Column(String(255))
    status = Column(String(50), default='active')  # active, completed, archived
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    conversation_metadata = Column(JSON, default={})
    
    project = relationship("Project", back_populates="conversations")
    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan")


class Message(Base):
    """A single message in a conversation."""
    __tablename__ = 'messages'
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    conversation_id = Column(String(36), ForeignKey('conversations.id'), nullable=False)
    role = Column(String(50), nullable=False)  # user, assistant, system
    content = Column(Text)
    content_type = Column(String(50), default='text')  # text, json, command, question
    cad_commands = Column(JSON)
    validation_result = Column(JSON)
    created_at = Column(DateTime, default=datetime.utcnow)
    message_metadata = Column(JSON, default={})
    
    conversation = relationship("Conversation", back_populates="messages")


class DesignFeedback(Base):
    """User feedback on designs."""
    __tablename__ = 'design_feedback'
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    design_version_id = Column(String(36), ForeignKey('design_versions.id'), nullable=False)
    rating = Column(Integer)  # 1-5
    comments = Column(Text)
    issues = Column(JSON)
    created_at = Column(DateTime, default=datetime.utcnow)
    created_by = Column(String(255))


# ============================================================
# VECTOR DATABASE (Semantic Memory) - Qdrant
# ============================================================

@dataclass
class VectorDocument:
    """Document for vector storage."""
    id: str
    collection: str
    content: str
    embedding: List[float]
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())


class SemanticMemory:
    """Semantic memory using Qdrant vector database."""
    
    def __init__(self, host: str = "localhost", port: int = 6333):
        self.host = host
        self.port = port
        self.client = None
        self._collections = {
            "solutions": "successful CAD solutions with requirements",
            "designs": "previous designs with feature trees",
            "corrections": "error corrections and repairs",
            "knowledge": "engineering knowledge and patterns",
            "api_examples": "FreeCAD API usage examples",
        }
    
    def connect(self):
        """Connect to Qdrant."""
        try:
            from qdrant_client import QdrantClient
            self.client = QdrantClient(host=self.host, port=self.port)
            self._ensure_collections()
            return True
        except ImportError:
            print("Qdrant client not installed. Semantic memory unavailable.")
            return False
        except Exception as e:
            print(f"Failed to connect to Qdrant: {e}")
            return False
    
    def _ensure_collections(self):
        """Create collections if they don't exist."""
        if not self.client:
            return
        
        from qdrant_client.models import Distance, VectorParams
        
        for name, description in self._collections.items():
            try:
                self.client.get_collection(name)
            except:
                self.client.create_collection(
                    collection_name=name,
                    vectors_config=VectorParams(size=384, distance=Distance.COSINE),
                )
    
    def add_document(self, doc: VectorDocument) -> bool:
        """Add a document to semantic memory."""
        if not self.client:
            return False
        
        try:
            from qdrant_client.models import PointStruct
            
            point = PointStruct(
                id=doc.id,
                vector=doc.embedding,
                payload={
                    "content": doc.content,
                    "metadata": doc.metadata,
                    "timestamp": doc.timestamp,
                    "collection": doc.collection
                }
            )
            
            self.client.upsert(
                collection_name=doc.collection,
                points=[point]
            )
            return True
        except Exception as e:
            print(f"Failed to add document: {e}")
            return False
    
    def search(self, collection: str, query_vector: List[float], 
               limit: int = 5, filter: Dict[str, Any] = None) -> List[Dict[str, Any]]:
        """Search for similar documents."""
        if not self.client:
            return []
        
        try:
            from qdrant_client.models import Filter
            
            qdrant_filter = None
            if filter:
                # Build Qdrant filter
                from qdrant_client.models import FieldCondition, MatchValue
                conditions = []
                for key, value in filter.items():
                    conditions.append(FieldCondition(key=key, match=MatchValue(value=value)))
                qdrant_filter = Filter(must=conditions)
            
            results = self.client.search(
                collection_name=collection,
                query_vector=query_vector,
                query_filter=qdrant_filter,
                limit=limit
            )
            
            return [
                {
                    "id": r.id,
                    "score": r.score,
                    "content": r.payload.get("content"),
                    "metadata": r.payload.get("metadata"),
                    "timestamp": r.payload.get("timestamp")
                }
                for r in results
            ]
        except Exception as e:
            print(f"Search failed: {e}")
            return []


# ============================================================
# MEMORY MANAGER (Unified Interface)
# ============================================================

class MemoryManager:
    """Unified memory manager for all three memory levels."""
    
    def __init__(self, postgres_url: str = None, qdrant_host: str = "localhost", qdrant_port: int = 6333):
        self.postgres_url = postgres_url or os.environ.get("POSTGRES_URL", "sqlite:///memory.db")
        self.qdrant_host = qdrant_host
        self.qdrant_port = qdrant_port
        
        # Initialize PostgreSQL
        self.engine = create_engine(
            self.postgres_url,
            poolclass=StaticPool if "sqlite" in self.postgres_url else None,
            echo=False
        )
        Base.metadata.create_all(self.engine)
        self.SessionLocal = sessionmaker(bind=self.engine)
        
        # Initialize Qdrant
        self.semantic = SemanticMemory(qdrant_host, qdrant_port)
        self.qdrant_connected = self.semantic.connect()
        
        # Working memory (in-memory, per thread)
        self._working_memory: Dict[str, Any] = {}
    
    def get_db(self) -> Session:
        """Get database session."""
        return self.SessionLocal()
    
    # ========================================================
    # WORKING MEMORY (LangGraph state)
    # ========================================================
    
    def set_working(self, thread_id: str, key: str, value: Any):
        """Set working memory for a thread."""
        if thread_id not in self._working_memory:
            self._working_memory[thread_id] = {}
        self._working_memory[thread_id][key] = value
    
    def get_working(self, thread_id: str, key: str = None) -> Any:
        """Get working memory for a thread."""
        mem = self._working_memory.get(thread_id, {})
        if key:
            return mem.get(key)
        return mem
    
    def clear_working(self, thread_id: str):
        """Clear working memory for a thread."""
        if thread_id in self._working_memory:
            del self._working_memory[thread_id]
    
    # ========================================================
    # PROJECT MEMORY (PostgreSQL)
    # ========================================================
    
    def create_project(self, name: str, description: str = "", owner: str = None, 
                       metadata: Dict = None) -> Project:
        """Create a new project."""
        db = self.get_db()
        try:
            project = Project(name=name, description=description, owner=owner, metadata=metadata or {})
            db.add(project)
            db.commit()
            db.refresh(project)
            return project
        finally:
            db.close()
    
    def get_project(self, project_id: str) -> Optional[Project]:
        """Get project by ID."""
        db = self.get_db()
        try:
            return db.query(Project).filter(Project.id == project_id).first()
        finally:
            db.close()
    
    def list_projects(self, owner: str = None) -> List[Project]:
        """List all projects."""
        db = self.get_db()
        try:
            query = db.query(Project)
            if owner:
                query = query.filter(Project.owner == owner)
            return query.order_by(Project.updated_at.desc()).all()
        finally:
            db.close()
    
    def create_design(self, project_id: str, name: str, part_type: str = None,
                      description: str = "", metadata: Dict = None) -> Design:
        """Create a new design in a project."""
        db = self.get_db()
        try:
            design = Design(
                project_id=project_id,
                name=name,
                part_type=part_type,
                description=description,
                metadata=metadata or {}
            )
            db.add(design)
            db.commit()
            db.refresh(design)
            return design
        finally:
            db.close()
    
    def save_design_version(self, design_id: str, version: int, requirements: Dict,
                            cad_commands: List, freecad_path: str = None,
                            step_path: str = None, stl_path: str = None,
                            validation: Dict = None, created_by: str = None) -> DesignVersion:
        """Save a new version of a design."""
        db = self.get_db()
        try:
            version_obj = DesignVersion(
                design_id=design_id,
                version_number=version,
                requirements_snapshot=requirements,
                cad_commands=cad_commands,
                freecad_file_path=freecad_path,
                step_file_path=step_path,
                stl_file_path=stl_path,
                geometry_validation=validation,
                created_by=created_by
            )
            db.add(version_obj)
            
            # Update design current version
            design = db.query(Design).filter(Design.id == design_id).first()
            if design:
                design.current_version = version
                design.updated_at = datetime.utcnow()
            
            db.commit()
            db.refresh(version_obj)
            return version_obj
        finally:
            db.close()
    
    def get_design_versions(self, design_id: str) -> List[DesignVersion]:
        """Get all versions of a design."""
        db = self.get_db()
        try:
            return db.query(DesignVersion).filter(
                DesignVersion.design_id == design_id
            ).order_by(DesignVersion.version_number).all()
        finally:
            db.close()
    
    def save_conversation(self, project_id: str, thread_id: str, title: str = None) -> Conversation:
        """Create or get a conversation."""
        db = self.get_db()
        try:
            conv = db.query(Conversation).filter(Conversation.thread_id == thread_id).first()
            if not conv:
                conv = Conversation(project_id=project_id, thread_id=thread_id, title=title)
                db.add(conv)
                db.commit()
                db.refresh(conv)
            return conv
        finally:
            db.close()
    
    def add_message(self, thread_id: str, role: str, content: str,
                    content_type: str = "text", cad_commands: List = None,
                    validation_result: Dict = None, metadata: Dict = None) -> Message:
        """Add a message to a conversation."""
        db = self.get_db()
        try:
            conv = db.query(Conversation).filter(Conversation.thread_id == thread_id).first()
            if not conv:
                return None
            
            msg = Message(
                conversation_id=conv.id,
                role=role,
                content=content,
                content_type=content_type,
                cad_commands=cad_commands,
                validation_result=validation_result,
                metadata=metadata or {}
            )
            db.add(msg)
            conv.updated_at = datetime.utcnow()
            db.commit()
            db.refresh(msg)
            return msg
        finally:
            db.close()
    
    def get_conversation_history(self, thread_id: str, limit: int = 50) -> List[Message]:
        """Get conversation message history."""
        db = self.get_db()
        try:
            conv = db.query(Conversation).filter(Conversation.thread_id == thread_id).first()
            if not conv:
                return []
            return db.query(Message).filter(
                Message.conversation_id == conv.id
            ).order_by(Message.created_at.desc()).limit(limit).all()
        finally:
            db.close()
    
    def save_feedback(self, design_version_id: str, rating: int, 
                      comments: str = "", issues: List = None, created_by: str = None) -> DesignFeedback:
        """Save user feedback on a design."""
        db = self.get_db()
        try:
            feedback = DesignFeedback(
                design_version_id=design_version_id,
                rating=rating,
                comments=comments,
                issues=issues or [],
                created_by=created_by
            )
            db.add(feedback)
            db.commit()
            db.refresh(feedback)
            return feedback
        finally:
            db.close()
    
    # ========================================================
    # SEMANTIC MEMORY (Qdrant)
    # ========================================================
    
    def embed_text(self, text: str) -> List[float]:
        """Generate embedding for text (placeholder - use real embedding model)."""
        # In production, use sentence-transformers or OpenAI embeddings
        # This is a deterministic hash-based fallback
        import hashlib
        hash_obj = hashlib.md5(text.encode())
        # Create pseudo-embedding from hash
        hash_bytes = hash_obj.digest()
        embedding = []
        for i in range(384):
            embedding.append((hash_bytes[i % 16] / 255.0) * 2 - 1)
        return embedding
    
    def store_solution(self, requirements: Dict, cad_commands: List, 
                       validation: Dict, design_type: str, metadata: Dict = None) -> str:
        """Store a successful CAD solution in semantic memory."""
        if not self.qdrant_connected:
            return ""
        
        content = f"Requirements: {json.dumps(requirements)}\nCommands: {json.dumps(cad_commands)}"
        embedding = self.embed_text(content)
        
        doc = VectorDocument(
            id=str(uuid.uuid4()),
            collection="solutions",
            content=content,
            embedding=embedding,
            metadata={
                "design_type": design_type,
                "validation_passed": validation.get("overall_status") == "pass",
                "command_count": len(cad_commands),
                **(metadata or {})
            }
        )
        
        self.semantic.add_document(doc)
        return doc.id
    
    def store_correction(self, error: str, failed_command: Dict, 
                         corrected_command: Dict, analysis: Dict) -> str:
        """Store an error correction pattern."""
        if not self.qdrant_connected:
            return ""
        
        content = f"Error: {error}\nFailed: {json.dumps(failed_command)}\nFixed: {json.dumps(corrected_command)}"
        embedding = self.embed_text(content)
        
        doc = VectorDocument(
            id=str(uuid.uuid4()),
            collection="corrections",
            content=content,
            embedding=embedding,
            metadata={
                "error_type": analysis.get("root_cause", "unknown"),
                "operation": failed_command.get("operation", "unknown")
            }
        )
        
        self.semantic.add_document(doc)
        return doc.id
    
    def find_similar_solutions(self, requirements: Dict, design_type: str = None, 
                               limit: int = 5) -> List[Dict[str, Any]]:
        """Find similar successful solutions."""
        if not self.qdrant_connected:
            return []
        
        query_text = json.dumps(requirements)
        embedding = self.embed_text(query_text)
        
        filter_dict = {"design_type": design_type} if design_type else None
        
        return self.semantic.search("solutions", embedding, limit=5, filter=filter_dict)
    
    def find_corrections(self, error: str, operation: str = None, limit: int = 3) -> List[Dict[str, Any]]:
        """Find similar error corrections."""
        if not self.qdrant_connected:
            return []
        
        embedding = self.embed_text(f"Error: {error}")
        
        filter_dict = {"operation": operation} if operation else None
        
        return self.semantic.search("corrections", embedding, limit=limit, filter=filter_dict)
    
    def store_knowledge(self, topic: str, content: str, category: str, metadata: Dict = None) -> str:
        """Store engineering knowledge."""
        if not self.qdrant_connected:
            return ""
        
        embedding = self.embed_text(content)
        
        doc = VectorDocument(
            id=str(uuid.uuid4()),
            collection="knowledge",
            content=f"{topic}: {content}",
            embedding=embedding,
            metadata={"category": category, **(metadata or {})}
        )
        
        self.semantic.add_document(doc)
        return doc.id


# ============================================================
# FACTORY & INTEGRATION
# ============================================================

def create_memory_manager(postgres_url: str = None, 
                          qdrant_host: str = "localhost", 
                          qdrant_port: int = 6333) -> MemoryManager:
    """Factory function to create memory manager."""
    return MemoryManager(postgres_url, qdrant_host, qdrant_port)


# Integration with CAD Agent
class AgentMemoryIntegration:
    """Integrates memory system with CAD agent."""
    
    def __init__(self, memory: MemoryManager):
        self.memory = memory
    
    def on_requirements_extracted(self, thread_id: str, requirements: Dict):
        """Store extracted requirements in working memory."""
        self.memory.set_working(thread_id, "extracted_requirements", requirements)
    
    def on_question_generated(self, thread_id: str, question: Dict):
        """Store generated question."""
        self.memory.set_working(thread_id, "pending_question", question)
    
    def on_user_answer(self, thread_id: str, field: str, value: Any):
        """Record user answer."""
        answers = self.memory.get_working(thread_id, "user_answers") or {}
        answers[field] = value
        self.memory.set_working(thread_id, "user_answers", answers)
    
    def on_design_completed(self, thread_id: str, project_id: str, 
                            requirements: Dict, cad_commands: List,
                            validation: Dict, file_paths: Dict):
        """Persist completed design to project memory."""
        db = self.memory.get_db()
        try:
            # Create or get design
            design = self.memory.get_db().query(Design).filter(
                Design.project_id == project_id
            ).order_by(Design.updated_at.desc()).first()
            
            if not design:
                design = self.memory.create_design(
                    project_id=project_id,
                    name=f"Design_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}",
                    part_type=requirements.get("part_type", "custom")
                )
            
            version = design.current_version + 1
            self.memory.save_design_version(
                design_id=design.id,
                version=version,
                requirements=requirements,
                cad_commands=cad_commands,
                freecad_path=file_paths.get("fcstd"),
                step_path=file_paths.get("step"),
                stl_path=file_paths.get("stl"),
                validation=validation,
                created_by="agent"
            )
            
            # Store in semantic memory if validation passed
            if validation.get("overall_status") == "pass":
                self.memory.store_solution(
                    requirements=requirements,
                    cad_commands=cad_commands,
                    validation=validation,
                    design_type=requirements.get("part_type", "custom")
                )
            
            db.commit()
        finally:
            db.close()
    
    def on_error(self, thread_id: str, error: str, failed_command: Dict, 
                 corrected_command: Dict, analysis: Dict):
        """Store error correction in semantic memory."""
        self.memory.store_correction(
            error=error,
            failed_command=failed_command,
            corrected_command=corrected_command,
            analysis=analysis
        )
        
        # Also store in working memory for immediate retry
        self.memory.set_working(thread_id, "last_error", {
            "error": error,
            "failed_command": failed_command,
            "analysis": analysis
        })
    
    def find_relevant_context(self, requirements: Dict, design_type: str = None) -> Dict[str, Any]:
        """Retrieve relevant context for new design."""
        return {
            "similar_solutions": self.memory.find_similar_solutions(requirements, design_type),
            "corrections": self.memory.find_corrections("", requirements.get("part_type"))
        }


if __name__ == "__main__":
    print("Memory System - Phase 9")
    print("=" * 50)
    print("Three-level architecture:")
    print("  1. Working Memory (LangGraph state) - In-memory")
    print("  2. Project Memory (PostgreSQL) - Projects, designs, versions, conversations")
    print("  3. Semantic Memory (Qdrant) - Solutions, corrections, knowledge")
    print()
    print("PostgreSQL tables:")
    for table in [Project, Design, DesignVersion, DesignRequirements, Conversation, Message, DesignFeedback]:
        print(f"  {table.__tablename__}")
    print()
    print("Qdrant collections:")
    for name, desc in SemanticMemory()._collections.items():
        print(f"  {name}: {desc}")