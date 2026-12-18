grammar MerlinEx_PetriNetsSimple_txt_m_StateMachine
Transition_m_StateMachine returns Transition: 'transition_m_StateMachine' '{' 'input' input=[Place:ID] 'output' output=[Place:ID] '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
