grammar MerlinTSE_RoleBasedModelling_txt_m_RelationshipConstraints
RelationshipConstraint returns RelationshipConstraint: 'relationshipConstraint' '{' '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
