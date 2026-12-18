grammar MerlinA_ClassDiagrams_txt_m_Single
Class_m_Single returns Class: 'class_m_Single' name=ID '{' ('isAbstract' isAbstract=BOOLEAN)? ('parent' parent=[Class:ID])? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
