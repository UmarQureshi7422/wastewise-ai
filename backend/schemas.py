from dataclasses import dataclass
from typing import Optional

@dataclass
class Case:
    case_id: str
    equipment_type: str
    description: str
    budget_pkr: Optional[float] = None
    turnaround_days: Optional[int] = None
    desired_function: Optional[str] = None
    technical_constraints: Optional[str] = None
    image_path: Optional[str] = None

@dataclass
class Assessment:
    case_id: str
    predicted_class: Optional[str] = None
    recommended_pathway: Optional[str] = None
    estimated_cost_pkr: Optional[float] = None
    estimated_days: Optional[int] = None
    safety_warnings: Optional[str] = None
    missing_information: Optional[str] = None
    ai_reasoning: Optional[str] = None

@dataclass
class TechnicianReview:
    case_id: str
    technician_name: str
    review_status: str
    review_notes: Optional[str] = None
