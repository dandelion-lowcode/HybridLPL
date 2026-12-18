grammar MerlinA_StateMachines_txt_m_Timed
StateMachine_m_Timed returns StateMachine: 'stateMachine_m_Timed' name=ID '{' 'currentTime' currentTime=NUMBER '}';
TimedTransition returns TimedTransition: 'timedTransition' '{' 'src' src=[AbstractState:ID] 'tar' tar=[AbstractState:ID] 'afterTime' afterTime=NUMBER '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal NUMBER returns number: /-?[0-9]+(\.[0-9]+)?/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
