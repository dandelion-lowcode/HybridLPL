grammar CaponeCS_Factories_txt_Time
Machine_Time returns Machine: 'Machine' name=ID ':' 'delay' ':' delay=NUMBER 'end';
Conveyor_Time returns Conveyor: 'Conveyor' name=ID ':' 'delay' ':' delay=NUMBER 'end';
Part_Time returns Part: 'Part' name=ID 'timestamp' ':' timeStamp=NUMBER;
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal NUMBER returns number: /-?[0-9]+(\.[0-9]+)?/;
hidden terminal ML_COMMENT: /\/\*[\s\S]*?\*\//;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
