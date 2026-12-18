grammar MerlinTSE_RoleBasedModelling_txt_m_RoleInheritance
RoleInheritance returns RoleInheritance: 'roleInheritance' name=ID '{' 'super' super=[RoleType:ID] 'sub' sub=[RoleType:ID] '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
