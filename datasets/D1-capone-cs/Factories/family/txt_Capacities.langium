grammar CaponeCS_Factories_txt_Capacities
Conveyor_Capacities returns Conveyor: 'Conveyor' name=ID ':' 'max' '=' capacity=INT 'end';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal ML_COMMENT: /\/\*[\s\S]*?\*\//;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
