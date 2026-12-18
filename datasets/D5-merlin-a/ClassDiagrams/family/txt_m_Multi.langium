grammar MerlinA_ClassDiagrams_txt_m_Multi
Class_m_Multi returns Class: 'class_m_Multi' name=ID '{' ('isAbstract' isAbstract=BOOLEAN)? ('parents' parents+=[Class:ID] (',' parents+=[Class:ID])*)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
