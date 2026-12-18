grammar MerlinTSE_RoleBasedModelling_txt_m_OnCompartments
CompartmentType returns CompartmentType: 'compartmentType' name=ID '{' ('incoming' incoming+=[Relation:ID] (',' incoming+=[Relation:ID])*)? ('outgoing' outgoing+=[Relation:ID] (',' outgoing+=[Relation:ID])*)? ('relations' relations+=[Relation:ID] (',' relations+=[Relation:ID])*)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
