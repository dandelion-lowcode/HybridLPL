grammar MerlinTSE_RoleBasedModelling_txt_m_c1_or_m_OnCompartments
RoleType returns RoleType: 'roleType' name=ID '{' ('incoming' incoming+=[Relation:ID] (',' incoming+=[Relation:ID])*)? ('outgoing' outgoing+=[Relation:ID] (',' outgoing+=[Relation:ID])*)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
