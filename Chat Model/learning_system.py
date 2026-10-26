"""
Learning from Generation - Phase 10: Design Experience Records
Captures successful (and failed) design experiences for retrieval-augmented generation.
Enables continual improvement without model retraining.
"""

import os
import json
import uuid
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
from pathlib import Path
import hashlib


class ExperienceType(Enum):
    SUCCESS = "success"
    FAILURE = "failure"
    PARTIAL = "partial"


@dataclass
class DesignExperienceRecord:
    """
    A complete record of a design generation experience.
    Stored in semantic memory for retrieval-augmented generation.
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    
    # Problem description
    problem: str = ""                    # Natural language problem statement
    problem_hash: str = ""               # Hash for deduplication
    
    # Requirements that were given
    requirements: Dict[str, Any] = field(default_factory=dict)
    requirements_hash: str = ""          # Hash for similarity search
    
    # Strategy used (high-level plan)
    strategy: List[str] = field(default_factory=list)  # ["create_base_sketch", "pad", "create_holes", "fillet"]
    
    # Detailed CAD commands executed
    cad_commands: List[Dict[str, Any]] = field(default_factory=list)
    
    # Files generated
    file_paths: Dict[str, str] = field(default_factory=dict)  # {"fcstd": "...", "step": "...", "stl": "..."}
    
    # Validation results
    validation: Dict[str, Any] = field(default_factory=dict)
    geometry_validation: Dict[str, Any] = field(default_factory=dict)
    
    # Outcome
    experience_type: ExperienceType = ExperienceType.SUCCESS
    error_message: Optional[str] = None
    error_analysis: Optional[Dict[str, Any]] = None
    retry_count: int = 0
    
    # User feedback
    user_rating: Optional[int] = None      # 1-5
    user_feedback: Optional[str] = None
    
    # Context for retrieval
    part_type: str = ""                    # plate, bracket, shaft, etc.
    complexity_score: float = 0.0          # 0-1 based on feature count
    tags: List[str] = field(default_factory=list)  # "bracket", "mounting", "holes", "fillet"
    
    # Embedding for vector search
    embedding: List[float] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DesignExperienceRecord":
        # Handle enum conversion
        if "experience_type" in data and isinstance(data["experience_type"], str):
            data["experience_type"] = ExperienceType(data["experience_type"])
        return cls(**data)
    
    def compute_hashes(self):
        """Compute hashes for deduplication and similarity."""
        req_str = json.dumps(self.requirements, sort_keys=True)
        self.requirements_hash = hashlib.sha256(req_str.encode()).hexdigest()[:16]
        
        prob_str = self.problem.lower().strip()
        self.problem_hash = hashlib.sha256(prob_str.encode()).hexdigest()[:16]
    
    def compute_embedding(self) -> List[float]:
        """Generate embedding for vector search (hash-based fallback)."""
        content = f"{self.problem} {json.dumps(self.requirements)} {' '.join(self.strategy)}"
        hash_obj = hashlib.md5(content.encode())
        hash_bytes = hash_obj.digest()
        embedding = []
        for i in range(384):
            embedding.append((hash_bytes[i % 16] / 255.0) * 2 - 1)
        self.embedding = embedding
        return embedding
    
    def to_searchable_text(self) -> str:
        """Convert to text for embedding generation."""
        parts = [
            f"Problem: {self.problem}",
            f"Part type: {self.part_type}",
            f"Requirements: {json.dumps(self.requirements)}",
            f"Strategy: {' '.join(self.strategy)}",
            f"Tags: {' '.join(self.tags)}"
        ]
        return "\n".join(parts)


class ExperienceStore:
    """
    Stores and retrieves design experience records.
    Uses Qdrant for vector search, with local fallback.
    """
    
    def __init__(self, qdrant_host: str = "localhost", qdrant_port: int = 6333):
        self.qdrant_host = qdrant_host
        self.qdrant_port = qdrant_port
        self.client = None
        self.collection_name = "design_experiences"
        self._connect()
        
        # Local fallback storage
        self._local_store: Dict[str, DesignExperienceRecord] = {}
    
    def _connect(self):
        """Connect to Qdrant."""
        try:
            from qdrant_client import QdrantClient
            from qdrant_client.models import Distance, VectorParams
            self.client = QdrantClient(host=self.qdrant_host, port=self.qdrant_port)
            
            # Create collection if needed
            try:
                self.client.get_collection("design_experiences")
            except:
                self.client.create_collection(
                    collection_name="design_experiences",
                    vectors_config=VectorParams(size=384, distance=Distance.COSINE),
                )
        except Exception as e:
            print(f"Qdrant not available for experience store: {e}")
            self.client = None
    
    def store(self, record: DesignExperienceRecord) -> str:
        """Store an experience record."""
        record.compute_hashes()
        record.compute_embedding()
        
        # Check for duplicate
        if self.client:
            try:
                from qdrant_client.models import Filter, FieldCondition, MatchValue
                results = self.client.scroll(
                    collection_name="design_experiences",
                    scroll_filter=Filter(
                        must=[FieldCondition(key="problem_hash", match=MatchValue(value=record.problem_hash))]
                    ),
                    limit=1
                )
                if results[0]:
                    # Update existing
                    existing_id = results[0][0].id
                    self._update_qdrant(existing_id, record)
                    return existing_id
            except:
                pass
        
        return self._insert(record)
    
    def _insert(self, record: DesignExperienceRecord) -> str:
        """Insert new record."""
        if self.client:
            try:
                from qdrant_client.models import PointStruct
                point = PointStruct(
                    id=record.id,
                    vector=record.embedding,
                    payload={
                        **record.to_dict(),
                        "experience_type": record.experience_type.value
                    }
                )
                self.client.upsert(
                    collection_name="design_experiences",
                    points=[point]
                )
            except Exception as e:
                print(f"Qdrant insert failed: {e}")
        
        # Always store locally as backup
        self._local_store[record.id] = record
        return record.id
    
    def _update_qdrant(self, record_id: str, record: DesignExperienceRecord):
        """Update existing record in Qdrant."""
        if not self.client:
            return
        try:
            from qdrant_client.models import PointStruct
            point = PointStruct(
                id=record_id,
                vector=record.embedding,
                payload={
                    **record.to_dict(),
                    "experience_type": record.experience_type.value
                }
            )
            self.client.upsert(
                collection_name="design_experiences",
                points=[point]
            )
        except Exception as e:
            print(f"Qdrant update failed: {e}")
    
    def find_similar(self, requirements: Dict[str, Any], part_type: str = None,
                     limit: int = 5, min_score: float = 0.7) -> List[Dict[str, Any]]:
        """Find similar successful experiences."""
        # Create query embedding
        query_text = f"Requirements: {json.dumps(requirements)}"
        if part_type:
            query_text += f" Part type: {part_type}"
        
        # Hash-based embedding
        hash_obj = hashlib.md5(query_text.encode())
        hash_bytes = hash_obj.digest()
        embedding = []
        for i in range(384):
            embedding.append((hash_bytes[i % 16] / 255.0) * 2 - 1)
        
        # Search Qdrant
        if self.client:
            try:
                from qdrant_client.models import Filter, FieldCondition, MatchValue
                qdrant_filter = None
                if part_type:
                    from qdrant_client.models import Filter, FieldCondition, MatchValue
                    qdrant_filter = Filter(
                        must=[FieldCondition(key="part_type", match=MatchValue(value=part_type))]
                    )
                
                results = self.client.search(
                    collection_name="design_experiences",
                    query_vector=embedding,
                    query_filter=qdrant_filter,
                    limit=limit
                )
                
                return [
                    {
                        "id": r.id,
                        "score": r.score,
                        "record": r.payload
                    }
                    for r in results if r.score >= min_score
                ]
            except Exception as e:
                print(f"Qdrant search failed: {e}")
        
        # Fallback to local store
        return self._local_search(requirements, part_type, limit)
    
    def _local_search(self, requirements: Dict, part_type: str, limit: int) -> List[Dict[str, Any]]:
        """Fallback local search using requirement similarity."""
        results = []
        req_str = json.dumps(requirements, sort_keys=True)
        
        for record in self._local_store.values():
            if record.experience_type != ExperienceType.SUCCESS:
                continue
            if part_type and record.part_type != part_type:
                continue
            
            # Simple similarity based on shared keys
            rec_req = record.requirements
            common_keys = set(requirements.keys()) & set(rec_req.keys())
            if not common_keys:
                continue
            
            similarity = len(common_keys) / max(len(requirements), len(rec_req))
            if similarity > 0.3:
                results.append({
                    "id": record.id,
                    "score": similarity,
                    "record": record.to_dict()
                })
        
        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:limit]
    
    def get_by_id(self, record_id: str) -> Optional[DesignExperienceRecord]:
        """Get experience by ID."""
        if self.client:
            try:
                results = self.client.retrieve(
                    collection_name="design_experiences",
                    ids=[record_id]
                )
                if results:
                    payload = results[0].payload
                    return DesignExperienceRecord.from_dict(payload)
            except:
                pass
        
        return self._local_store.get(record_id)
    
    def add_feedback(self, record_id: str, rating: int, feedback: str = "") -> bool:
        """Add user feedback to an experience."""
        record = self.get_by_id(record_id)
        if not record:
            return False
        
        record.user_rating = rating
        record.user_feedback = feedback
        return self.store(record) is not None
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get store statistics."""
        stats = {
            "total_local": len(self._local_store),
            "by_type": {"success": 0, "failure": 0, "partial": 0},
            "by_part_type": {},
            "avg_rating": 0,
            "total_feedback": 0
        }
        
        ratings = []
        for record in self._local_store.values():
            stats["by_type"][record.experience_type.value] += 1
            stats["by_part_type"][record.part_type] = stats["by_part_type"].get(record.part_type, 0) + 1
            if record.user_rating:
                ratings.append(record.user_rating)
        
        if ratings:
            stats["avg_rating"] = sum(ratings) / len(ratings)
            stats["total_feedback"] = len(ratings)
        
        return stats


class RAGPlanner:
    """
    Retrieval-Augmented Generation for CAD planning.
    Retrieves relevant experiences and injects them into the planning prompt.
    """
    
    def __init__(self, experience_store: ExperienceStore):
        self.store = experience_store
    
    def enhance_planning_prompt(self, base_prompt: str, requirements: Dict[str, Any],
                                part_type: str = None, max_examples: int = 3,
                                retrieved_examples: Optional[List[Dict[str, Any]]] = None) -> str:
        """Enhance planning prompt with retrieved experiences."""
        similar = retrieved_examples
        if similar is None:
            similar = self.store.find_similar(requirements, part_type, limit=max_examples)
        
        if not similar:
            return base_prompt
        
        # Build examples section
        examples_text = "\n\n--- SIMILAR SUCCESSFUL DESIGNS ---\n"
        for i, sim in enumerate(similar, 1):
            record = sim.get("record", {})
            score = sim.get("score", 0)
            
            examples_text += f"\nExample {i} (similarity: {score:.2f}):\n"
            examples_text += f"Problem: {record.get('problem', 'N/A')}\n"
            examples_text += f"Requirements: {json.dumps(record.get('requirements', {}))}\n"
            examples_text += f"Strategy: {record.get('strategy', [])}\n"
            if record.get('cad_commands'):
                examples_text += f"Commands: {len(record['cad_commands'])} operations\n"
            examples_text += f"Validation: {record.get('validation', {}).get('overall_status', 'unknown')}\n"
        
        enhanced_prompt = base_prompt + examples_text + "\n\n--- YOUR TASK ---\n"
        enhanced_prompt += "Use the above examples as reference patterns. Adapt the strategy to the new requirements.\n"
        
        return enhanced_prompt
    
    def enhance_error_correction(self, error: str, failed_command: Dict,
                                 requirements: Dict, part_type: str = None) -> List[Dict[str, Any]]:
        """Retrieve relevant error corrections."""
        query = f"Error: {error}\nOperation: {failed_command.get('operation', 'unknown')}"
        embedding = self._text_to_embedding(query)
        
        # Search corrections collection
        corrections = []
        if self.store.client:
            try:
                from qdrant_client.models import Filter, FieldCondition, MatchValue
                results = self.store.client.search(
                    collection_name="corrections",
                    query_vector=embedding,
                    limit=3
                )
                corrections = [
                    {
                        "error": r.payload.get("content", "").split("\n")[0],
                        "correction": r.payload.get("content", "").split("\n")[-1] if "\n" in r.payload.get("content", "") else "",
                        "score": r.score
                    }
                    for r in results
                ]
            except:
                pass
        
        return corrections
    
    def _text_to_embedding(self, text: str) -> List[float]:
        """Convert text to embedding vector."""
        hash_obj = hashlib.md5(text.encode())
        hash_bytes = hash_obj.digest()
        return [(hash_bytes[i % 16] / 255.0) * 2 - 1 for i in range(384)]


class ExperienceCapture:
    """
    Automatically captures design experiences during agent execution.
    Integrates with AgentMemoryIntegration.
    """
    
    def __init__(self, experience_store: ExperienceStore, memory_manager=None):
        self.store = experience_store
        self.memory = memory_manager
        self._current_experience: Optional[DesignExperienceRecord] = None
    
    def start_experience(self, problem: str, requirements: Dict[str, Any]) -> DesignExperienceRecord:
        """Start recording a new design experience."""
        self._current_experience = DesignExperienceRecord(
            problem=problem,
            requirements=requirements,
            part_type=requirements.get("part_type", "custom"),
            tags=self._extract_tags(requirements)
        )
        self._current_experience.compute_hashes()
        return self._current_experience
    
    def record_strategy(self, strategy: List[str]):
        """Record the high-level strategy used."""
        if self._current_experience:
            self._current_experience.strategy = strategy
    
    def record_commands(self, commands: List[Dict[str, Any]]):
        """Record the CAD commands executed."""
        if self._current_experience:
            self._current_experience.cad_commands = commands
    
    def record_files(self, file_paths: Dict[str, str]):
        """Record generated file paths."""
        if self._current_experience:
            self._current_experience.file_paths = file_paths
    
    def record_validation(self, validation: Dict[str, Any], geometry_validation: Dict[str, Any] = None):
        """Record validation results."""
        if self._current_experience:
            self._current_experience.validation = validation
            if geometry_validation:
                self._current_experience.geometry_validation = geometry_validation
            
            # Determine experience type
            overall = validation.get("overall_status", "unknown")
            if overall == "pass":
                self._current_experience.experience_type = ExperienceType.SUCCESS
            elif overall in ["validation_failed", "error"]:
                self._current_experience.experience_type = ExperienceType.FAILURE
            else:
                self._current_experience.experience_type = ExperienceType.PARTIAL
    
    def record_error(self, error_message: str, error_analysis: Dict[str, Any] = None):
        """Record error information."""
        if self._current_experience:
            self._current_experience.error_message = error_message
            self._current_experience.error_analysis = error_analysis
            self._current_experience.experience_type = ExperienceType.FAILURE
    
    def record_retry(self):
        """Increment retry counter."""
        if self._current_experience:
            self._current_experience.retry_count += 1
    
    def finalize(self, user_rating: int = None, user_feedback: str = None) -> Optional[str]:
        """Finalize and store the experience."""
        if not self._current_experience:
            return None
        
        if user_rating:
            self._current_experience.user_rating = user_rating
        if user_feedback:
            self._current_experience.user_feedback = user_feedback
        
        # Compute complexity
        self._current_experience.complexity_score = self._compute_complexity(self._current_experience)
        
        # Store
        record_id = self.store.store(self._current_experience)
        self._current_experience = None
        return record_id
    
    def _extract_tags(self, requirements: Dict) -> List[str]:
        """Extract searchable tags from requirements."""
        tags = []
        if requirements.get("part_type"):
            tags.append(requirements["part_type"])
        if requirements.get("holes", {}).get("count"):
            tags.append("holes")
        if requirements.get("features", {}).get("fillet_radius"):
            tags.append("fillet")
        if requirements.get("features", {}).get("chamfer_distance"):
            tags.append("chamfer")
        if requirements.get("features", {}).get("keyway"):
            tags.append("keyway")
        if requirements.get("material"):
            tags.append("material")
        return tags
    
    def _compute_complexity(self, record: DesignExperienceRecord) -> float:
        """Compute complexity score 0-1 based on feature count."""
        score = 0.0
        cmd_count = len(record.cad_commands)
        score += min(cmd_count / 20.0, 0.5)  # Up to 0.5 for command count
        
        req = record.requirements
        if req.get("holes", {}).get("count", 0) > 4:
            score += 0.1
        if req.get("features", {}).get("fillet_radius"):
            score += 0.1
        if req.get("features", {}).get("chamfer_distance"):
            score += 0.1
        if req.get("holes", {}).get("pattern") == "circle":
            score += 0.1
        
        return min(score, 1.0)


# Integration with AgentMemoryIntegration
class EnhancedAgentMemoryIntegration:
    """
    Enhanced integration that captures experiences and enables RAG.
    """
    
    def __init__(self, memory_manager, experience_store: ExperienceStore):
        self.memory = memory_manager
        self.experience_store = experience_store
        self.rag_planner = RAGPlanner(experience_store)
        self.capture = ExperienceCapture(experience_store, memory_manager)
        self._thread_experiences: Dict[str, DesignExperienceRecord] = {}
    
    def on_requirements_extracted(self, thread_id: str, requirements: Dict):
        """Start experience capture when requirements are extracted."""
        problem = self.memory.get_working(thread_id, "user_input") or ""
        self._thread_experiences[thread_id] = self.capture.start_experience(problem, requirements)
    
    def on_strategy_generated(self, thread_id: str, strategy: List[str]):
        """Record the strategy."""
        if thread_id in self._thread_experiences:
            self._thread_experiences[thread_id].strategy = strategy
    
    def on_commands_generated(self, thread_id: str, commands: List[Dict]):
        """Record commands."""
        if thread_id in self._thread_experiences:
            self._thread_experiences[thread_id].cad_commands = commands
    
    def on_freecad_execution(self, thread_id: str, results: List[Dict], file_paths: Dict = None):
        """Record execution results and files."""
        if thread_id in self._thread_experiences:
            exp = self._thread_experiences[thread_id]
            self.capture.record_commands(exp.cad_commands)
            if file_paths:
                self.capture.record_files(file_paths)
    
    def on_validation(self, thread_id: str, validation: Dict, geometry_validation: Dict = None):
        """Record validation results."""
        if thread_id in self._thread_experiences:
            self.capture.record_validation(validation, geometry_validation)
    
    def on_error(self, thread_id: str, error: str, failed_command: Dict,
                 corrected_command: Dict = None, analysis: Dict = None):
        """Record error and correction."""
        if thread_id in self._thread_experiences:
            exp = self._thread_experiences[thread_id]
            self.capture.record_error(error, analysis)
            self.capture.record_retry()
            
            if corrected_command:
                # Store correction pattern
                self.experience_store.store_correction(
                    error=error,
                    failed_command=failed_command,
                    corrected_command=corrected_command,
                    analysis=analysis or {}
                )
    
    def on_design_completed(self, thread_id: str, project_id: str,
                            requirements: Dict, cad_commands: List,
                            validation: Dict, file_paths: Dict,
                            user_rating: int = None, user_feedback: str = None):
        """Finalize and store the complete experience."""
        if thread_id not in self._thread_experiences:
            return
        
        exp = self._thread_experiences[thread_id]
        self.capture.record_commands(cad_commands)
        self.capture.record_files(file_paths or {})
        self.capture.record_validation(validation)
        
        record_id = self.capture.finalize(user_rating, user_feedback)
        
        if record_id:
            # Store in project memory
            self._persist_to_project_memory(thread_id, project_id, requirements, 
                                           cad_commands, validation, file_paths, record_id)
            
            # Clean up
            del self._thread_experiences[thread_id]
    
    def _persist_to_project_memory(self, thread_id: str, project_id: str,
                                   requirements: Dict, cad_commands: List,
                                   validation: Dict, file_paths: Dict, record_id: str):
        """Persist to project memory (PostgreSQL)."""
        if not self.memory:
            return
        
        db = self.memory.get_db()
        try:
            # Get or create design
            design = db.query(Design).filter(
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
                self.experience_store.store(
                    DesignExperienceRecord(
                        id=record_id,
                        problem=self.memory.get_working(thread_id, "user_input") or "",
                        requirements=requirements,
                        strategy=self._thread_experiences[thread_id].strategy,
                        cad_commands=cad_commands,
                        file_paths=file_paths,
                        validation=validation,
                        experience_type=ExperienceType.SUCCESS,
                        part_type=requirements.get("part_type", "custom")
                    )
                )
            
            db.commit()
        finally:
            db.close()
    
    def enhance_planning(self, thread_id: str, base_prompt: str, requirements: Dict, 
                         part_type: str = None) -> str:
        """Enhance planning prompt with retrieved experiences."""
        return self.rag_planner.enhance_planning_prompt(base_prompt, requirements, part_type)
    
    def get_error_corrections(self, error: str, failed_command: Dict,
                              requirements: Dict, part_type: str = None) -> List[Dict]:
        """Get relevant error corrections."""
        return self.rag_planner.enhance_error_correction(error, failed_command, requirements, part_type)
    
    def get_relevant_context(self, requirements: Dict, part_type: str = None) -> Dict[str, Any]:
        """Get relevant context for new design."""
        similar = self.experience_store.find_similar(requirements, part_type, limit=5)
        corrections = self.experience_store.find_corrections(
            "", requirements.get("part_type", ""), limit=3
        )
        
        return {
            "similar_solutions": similar,
            "corrections": corrections
        }


if __name__ == "__main__":
    print("Learning from Generation - Phase 10")
    print("=" * 50)
    print("Components:")
    print("  DesignExperienceRecord - Complete experience capture")
    print("  ExperienceStore - Qdrant + local storage with vector search")
    print("  RAGPlanner - Retrieval-augmented CAD planning")
    print("  ExperienceCapture - Automatic experience capture during agent run")
    print("  EnhancedAgentMemoryIntegration - Full agent integration")
    print()
    print("Features:")
    print("  - Automatic experience capture during agent execution")
    print("  - Vector similarity search for similar problems")
    print("  - Retrieval-augmented CAD planning")
    print("  - Error correction pattern storage")
    print("  - User feedback collection (1-5 rating)")
    print("  - Deduplication via problem/requirement hashing")
    print("  - Complexity scoring for retrieval ranking")
    print("  - Tag-based filtering (part_type, features)")
    print("  - Local fallback when Qdrant unavailable")