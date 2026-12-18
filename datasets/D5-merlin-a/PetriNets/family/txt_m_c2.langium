grammar MerlinA_PetriNets_txt_m_c2
Transition_m_c2 returns Transition: 'transition_m_c2' name=ID '{' ('ins' ins+=[Place:ID] (',' ins+=[Place:ID])*)? ('outs' outs+=[Place:ID] (',' outs+=[Place:ID])*)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
