grammar CaponeCS_Factories_txt_ConveyorBreak
Conveyor_ConveyorBreak returns Conveyor: 'Conveyor' name=ID ':' 'broken' ':' broken=BOOLEAN 'end';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal ML_COMMENT: /\/\*[\s\S]*?\*\//;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
