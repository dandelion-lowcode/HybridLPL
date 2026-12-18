grammar CaponePL_StateMachines_txt_Hierarchy
CompositeState returns CompositeState: 'compositeState' name=ID '{' ('isInitial' isInitial=BOOLEAN)? ('isFinal' isFinal=BOOLEAN)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
