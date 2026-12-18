grammar MerlinA_StateMachines_txt_m_c1
ImmediateTransition returns ImmediateTransition: 'immediateTransition' '{' 'src' src=[AbstractState:ID] 'tar' tar=[AbstractState:ID] '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
