grammar MerlinEx_ECommerce_txt_m_Categories_m_c1
Product_m_Categories_m_c1 returns Product: 'product_m_Categories_m_c1' name=ID '{' 'price' price=NUMBER 'categories' categories+=[Category:ID] (',' categories+=[Category:ID])* '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal NUMBER returns number: /-?[0-9]+(\.[0-9]+)?/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
