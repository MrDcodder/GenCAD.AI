import json
import re
from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional
from datetime import datetime

@dataclass
class RequirementUnderstandingExample:
    input: str
    output: Dict[str, Any]
    metadata: Dict[str, Any] = field(default_factory=dict)

def extract_requirements(query: str) -> Dict[str, Any]:
    req = {
        'part_type': 'unknown',
        'dimensions': {},
        'features': {},
        'tolerances': {},
        'material': None,
        'units': 'mm'
    }
    q = query.lower()
    
    if 'plate' in q:
        req['part_type'] = 'plate'
    elif 'shaft' in q:
        req['part_type'] = 'shaft'
    elif 'bracket' in q:
        req['part_type'] = 'bracket'
    elif 'cylinder' in q:
        req['part_type'] = 'cylinder'
    elif 'cone' in q:
        req['part_type'] = 'cone'
    elif 'spacer' in q:
        req['part_type'] = 'spacer'
    elif 'hinge' in q:
        req['part_type'] = 'hinge'
    
    # Extract dimensions
    dim_match = re.search(r'(\d+(?:\.\d+)?)\s*[×x]\s*(\d+(?:\.\d+)?)\s*[×x]\s*(\d+(?:\.\d+)?)', q)
    if dim_match:
        req['dimensions']['width'] = float(dim_match.group(1))
        req['dimensions']['height'] = float(dim_match.group(2))
        req['dimensions']['thickness'] = float(dim_match.group(3))
    
    hole_match = re.search(r'(\d+(?:\.\d+)?)\s*mm\s*diameter', q)
    if hole_match:
        req['features']['holes'] = True
        req['features']['hole_diameter'] = float(hole_match.group(1))
    
    fillet_match = re.search(r'(\d+(?:\.\d+)?)\s*mm\s*fillet', q)
    if fillet_match:
        req['features']['fillet'] = True
        req['features']['fillet_radius'] = float(fillet_match.group(1))
    
    chamfer_match = re.search(r'(\d+(?:\.\d+)?)\s*mm\s*chamfer', q)
    if chamfer_match:
        req['features']['chamfer'] = True
        req['features']['chamfer_distance'] = float(chamfer_match.group(1))
    
    if 'thread' in q or 'm' in q:
        req['features']['threads'] = True
    
    if 'slot' in q:
        req['features']['slots'] = True
    
    if 'keyway' in q:
        req['features']['keyway'] = True
    
    if 'aluminum' in q or 'al' in q:
        req['material'] = 'aluminum'
    elif 'steel' in q:
        req['material'] = 'steel'
    elif 'plastic' in q:
        req['material'] = 'plastic'
    elif 'brass' in q:
        req['material'] = 'brass'
    
    if 'mm' in q:
        req['units'] = 'mm'
    elif 'cm' in q:
        req['units'] = 'cm'
    elif 'm' in q:
        req['units'] = 'm'
    
    return req

input_path = 'c:\\Users\\Gamer\\Documents\\project\\Chat Model\\datasets\\processed\\user_query_models\\sample_250_queries.jsonl'
output_path = 'c:\\Users\\Gamer\\Documents\\project\\Chat Model\\datasets\\processed\\structured_250_queries.jsonl'

with open(input_path, 'r', encoding='utf-8') as fin, \
     open(output_path, 'w', encoding='utf-8') as fout:
    
    for i, line in enumerate(fin, 1):
        data = json.loads(line)
        query = data['query']
        metadata = data['metadata']
        requirements = extract_requirements(query)
        
        output_line = {
            'input': query,
            'output': requirements,
            'metadata': {
                **metadata,
                'processed_date': datetime.utcnow().isoformat(),
                'extraction_method': 'rule_based'
            }
        }
        fout.write(json.dumps(output_line, ensure_ascii=False) + '\n')
        
        if i <= 5:
            print(f'Query {i}: part_type={requirements["part_type"]}, dims={requirements["dimensions"]}')
    
print(f'Processed {i} queries')
print(f'Output written to: {output_path}')