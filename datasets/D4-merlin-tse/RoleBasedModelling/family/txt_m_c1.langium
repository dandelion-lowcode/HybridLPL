grammar MerlinTSE_RoleBasedModelling_txt_m_c1
RoleModel returns RoleModel: 'roleModel' name=ID '{' ('relations' relations+=[Relation:ID] (',' relations+=[Relation:ID])*)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
