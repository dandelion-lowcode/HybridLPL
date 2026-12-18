grammar MerlinTSE_RunningExample_txt_m_StateMachine
Transition_m_StateMachine returns Transition: 'transition_m_StateMachine' '{' 'ins' ins=[Place:ID] 'outs' outs=[Place:ID] '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
