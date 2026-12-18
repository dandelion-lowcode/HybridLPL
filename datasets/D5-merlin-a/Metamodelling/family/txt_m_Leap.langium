grammar MerlinA_Metamodelling_txt_m_Leap
Potency_m_Leap returns Potency: 'potency_m_Leap' '{' 'potency' potency=INT 'isLeap' isLeap=BOOLEAN '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
