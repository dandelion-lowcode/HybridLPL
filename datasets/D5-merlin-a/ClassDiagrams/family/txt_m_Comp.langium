grammar MerlinA_ClassDiagrams_txt_m_Comp
Role_m_Comp returns Role: 'role_m_Comp' name=ID '{' ('playedBy' playedBy=[Class:ID])? ('isComp' isComp=BOOLEAN)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
