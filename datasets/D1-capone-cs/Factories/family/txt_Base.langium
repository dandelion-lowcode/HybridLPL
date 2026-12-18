grammar CaponeCS_Factories_txt_Base
Factory returns Factory: 'Factory' ':';
Conveyor returns Conveyor: 'Conveyor' name=ID ':' 'end';
Part returns Part: 'Part' name=ID;
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal ML_COMMENT: /\/\*[\s\S]*?\*\//;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
