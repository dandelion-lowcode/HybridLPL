grammar MerlinA_ClassDiagrams_txt_m_Ref
Class_m_Ref returns Class: 'class_m_Ref' name=ID '{' ('isAbstract' isAbstract=BOOLEAN)? ('references' references+=[Role:ID] (',' references+=[Role:ID])*)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
