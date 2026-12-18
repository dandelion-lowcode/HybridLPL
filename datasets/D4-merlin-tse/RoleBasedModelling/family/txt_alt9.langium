grammar MerlinTSE_RoleBasedModelling_txt_alt9
RoleGroup returns RoleGroup: 'roleGroup' name=ID '{' ('incoming' incoming+=[Relation:ID] (',' incoming+=[Relation:ID])*)? ('outgoing' outgoing+=[Relation:ID] (',' outgoing+=[Relation:ID])*)? 'lower' lower=NUMBER 'upper' upper=NUMBER 'elements' elements+=[AbstractRole:ID] (',' elements+=[AbstractRole:ID])* '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal NUMBER returns number: /-?[0-9]+(\.[0-9]+)?/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
