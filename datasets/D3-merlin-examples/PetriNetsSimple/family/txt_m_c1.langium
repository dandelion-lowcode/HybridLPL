grammar MerlinEx_PetriNetsSimple_txt_m_c1
Transition_m_c1 returns Transition: 'transition_m_c1' '{' ('input' input+=[Place:ID] (',' input+=[Place:ID])*)? ('output' output+=[Place:ID] (',' output+=[Place:ID])*)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
