grammar MerlinA_ClassDiagrams_txt_m_Card
Role_m_Card returns Role: 'role_m_Card' name=ID '{' ('playedBy' playedBy=[Class:ID])? ('min' min=INT)? ('max' max=INT)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
