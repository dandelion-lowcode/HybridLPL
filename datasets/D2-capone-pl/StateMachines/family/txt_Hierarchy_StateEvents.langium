grammar CaponePL_StateMachines_txt_Hierarchy_StateEvents
CompositeState_StateEvents returns CompositeState: 'compositeState_StateEvents' name=ID '{' ('isInitial' isInitial=BOOLEAN)? ('isFinal' isFinal=BOOLEAN)? ('event' event=STRING)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
