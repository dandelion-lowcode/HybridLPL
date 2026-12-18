grammar MerlinTSE_RoleBasedModelling_txt_m_IntraRelationshipConstraints
IntraRelationshipConstraint returns IntraRelationshipConstraint: 'intraRelationshipConstraint' '{' 'relation' relation=[Relationship:ID] '}';
Cyclic returns Cyclic: 'cyclic' '{' 'relation' relation=[Relationship:ID] '}';
Total returns Total: 'total' '{' 'relation' relation=[Relationship:ID] '}';
Irreflexive returns Irreflexive: 'irreflexive' '{' 'relation' relation=[Relationship:ID] '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
