grammar MerlinTSE_RoleBasedModelling_txt_m_OnRelationships
Relationship returns Relationship: 'relationship' name=ID '{' 'first' first=[Place:ID] 'second' second=[Place:ID] '}';
Place returns Place: 'place' name=ID '{' 'lower' lower=NUMBER 'upper' upper=NUMBER 'part' part=PARTHOOD_LITERAL 'holder' holder=[RoleType:ID] '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal NUMBER returns number: /-?[0-9]+(\.[0-9]+)?/;
terminal PARTHOOD_LITERAL: /(Unconstrained|ExclusivePart|EssentialPart|MandatoryPart|InseparablePart|ShareablePart)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
