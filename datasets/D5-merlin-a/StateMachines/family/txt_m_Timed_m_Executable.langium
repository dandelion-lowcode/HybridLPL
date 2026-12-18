grammar MerlinA_StateMachines_txt_m_Timed_m_Executable
StateMachine_m_Timed_m_Executable returns StateMachine: 'stateMachine_m_Timed_m_Executable' name=ID '{' 'currentTime' currentTime=NUMBER 'current' current=[State:ID] '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal NUMBER returns number: /-?[0-9]+(\.[0-9]+)?/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
