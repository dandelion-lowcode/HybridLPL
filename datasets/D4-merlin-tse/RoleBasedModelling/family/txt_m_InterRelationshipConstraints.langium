grammar MerlinTSE_RoleBasedModelling_txt_m_InterRelationshipConstraints
InterRelationshipConstraint returns InterRelationshipConstraint: 'interRelationshipConstraint' '{' 'first' first=[Relationship:ID] 'second' second=[Relationship:ID] '}';
RelationshipImplication returns RelationshipImplication: 'relationshipImplication' '{' 'first' first=[Relationship:ID] 'second' second=[Relationship:ID] '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
