grammar MerlinA_StateMachines_txt_m_Timed_m_Guard_m_Actions
TimedTransition_m_Guard_m_Actions returns TimedTransition: 'timedTransition_m_Guard_m_Actions' '{' 'src' src=[AbstractState:ID] 'tar' tar=[AbstractState:ID] 'guard' guard=STRING 'actions' actions=STRING 'afterTime' afterTime=NUMBER '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal NUMBER returns number: /-?[0-9]+(\.[0-9]+)?/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
