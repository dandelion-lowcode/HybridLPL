grammar MerlinEx_ComponentLang_txt_Base
Arquitecture returns Arquitecture: 'arquitecture' '{' ('components' components+=[Component:ID] (',' components+=[Component:ID])*)? ('connectors' connectors+=[Connector:ID] (',' connectors+=[Connector:ID])*)? '}';
Component returns Component: 'component' name=ID '{' '}';
Port returns Port: 'port' name=ID '{' ('type' type=STRING)? '}';
Connector returns Connector: 'connector' name=ID '{' 'from' from=[Port:ID] 'to' to=[Port:ID] '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
