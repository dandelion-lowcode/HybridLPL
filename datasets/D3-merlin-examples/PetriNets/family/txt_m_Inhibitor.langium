grammar MerlinEx_PetriNets_txt_m_Inhibitor
Transition_m_Inhibitor returns Transition: 'transition_m_Inhibitor' '{' ('ins' ins+=[Place:ID] (',' ins+=[Place:ID])*)? ('outs' outs+=[Place:ID] (',' outs+=[Place:ID])*)? ('inh' inh+=[Place:ID] (',' inh+=[Place:ID])*)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
