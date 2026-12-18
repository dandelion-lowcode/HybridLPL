grammar MerlinA_Metamodelling_txt_m_Leap_m_Range
Potency_m_Leap_m_Range returns Potency: 'potency_m_Leap_m_Range' '{' 'potency' potency=INT 'isLeap' isLeap=BOOLEAN 'maxPotency' maxPotency=INT '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
