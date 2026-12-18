grammar MerlinA_ClassDiagrams_txt_m_Interfaces
Class_m_Interfaces returns Class: 'class_m_Interfaces' name=ID '{' ('isAbstract' isAbstract=BOOLEAN)? ('realizes' realizes+=[Interface:ID] (',' realizes+=[Interface:ID])*)? '}';
Interface returns Interface: 'interface' name=ID '{' '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
