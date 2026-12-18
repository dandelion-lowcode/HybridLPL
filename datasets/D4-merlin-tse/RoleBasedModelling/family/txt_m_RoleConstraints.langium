grammar MerlinTSE_RoleBasedModelling_txt_m_RoleConstraints
RoleConstraint returns RoleConstraint: 'roleConstraint' '{' 'first' first=[AbstractRole:ID] 'second' second=[AbstractRole:ID] '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
