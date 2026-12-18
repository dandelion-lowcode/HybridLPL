grammar CaponeCS_StateMachines_txt_Hierarchy
CompositeState returns CompositeState: 'composite' 'state' name=ID ('initial' isInitial=BOOLEAN)? ('final' isFinal=BOOLEAN)? 'end';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal ML_COMMENT: /\/\*[\s\S]*?\*\//;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
