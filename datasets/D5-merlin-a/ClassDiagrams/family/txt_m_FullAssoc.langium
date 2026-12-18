grammar MerlinA_ClassDiagrams_txt_m_FullAssoc
Association returns Association: 'association' name=ID '{' 'roles' roles+=[Role:ID] (',' roles+=[Role:ID])* '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
