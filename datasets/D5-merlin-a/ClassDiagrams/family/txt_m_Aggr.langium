grammar MerlinA_ClassDiagrams_txt_m_Aggr
Role_m_Aggr returns Role: 'role_m_Aggr' name=ID '{' ('playedBy' playedBy=[Class:ID])? ('isAggr' isAggr=BOOLEAN)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
