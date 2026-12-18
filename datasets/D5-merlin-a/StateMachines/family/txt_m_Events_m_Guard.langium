grammar MerlinA_StateMachines_txt_m_Events_m_Guard
EventTransition_m_Guard returns EventTransition: 'eventTransition_m_Guard' '{' 'src' src=[AbstractState:ID] 'tar' tar=[AbstractState:ID] 'guard' guard=STRING 'event' event=STRING '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
