grammar MerlinEx_ECommerce_txt_m_MultiLevel
Category_m_MultiLevel returns Category: 'category_m_MultiLevel' name=ID '{' ('subCategories' subCategories+=[Category:ID] (',' subCategories+=[Category:ID])*)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
