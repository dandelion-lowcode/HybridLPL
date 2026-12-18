grammar MerlinA_Metamodelling_txt_m_Range
Potency_m_Range returns Potency: 'potency_m_Range' '{' 'potency' potency=INT 'maxPotency' maxPotency=INT '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
