grammar MerlinA_ClassDiagrams_txt_m_Navig
Role_m_Navig returns Role: 'role_m_Navig' name=ID '{' ('playedBy' playedBy=[Class:ID])? ('navig' navig=BOOLEAN)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
