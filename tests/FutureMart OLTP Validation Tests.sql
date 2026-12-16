-- FutureMart OLTP integration tests. Run in psql against futuremart_db.
-- Requires the supplied seed script to have run successfully.
-- No persistent changes: the entire test session ends with ROLLBACK.
\pset pager off
BEGIN;
CREATE TEMP TABLE fm_test_results (test_name text, result text, detail text) ON COMMIT DROP;
DO $tests$
DECLARE
 v_customer bigint; v_product bigint; v_location bigint; v_supplier bigint;
 v_order bigint; v_loyalty bigint; v_count integer; v_sqlstate text; v_msg text;
BEGIN
 SELECT customer_id INTO v_customer FROM party.customer WHERE lower(email)='alice.smith@example.com' LIMIT 1;
 SELECT product_id INTO v_product FROM catalog.product WHERE sku='SKU-LAP-001' LIMIT 1;
 SELECT location_id INTO v_location FROM inventory.location WHERE location_name='Sandton City Store' LIMIT 1;
 SELECT supplier_id INTO v_supplier FROM catalog.supplier WHERE supplier_name='Apex Global Tech' LIMIT 1;
 IF v_customer IS NULL OR v_product IS NULL OR v_location IS NULL OR v_supplier IS NULL THEN
   INSERT INTO fm_test_results VALUES ('Prerequisites','FAIL','Run seed script first; required customer/product/location/supplier missing');
   RETURN;
 END IF;
 INSERT INTO fm_test_results VALUES ('Prerequisites','PASS','Seeded reference rows available');

 -- Test 1: multiple payments against one guest order. All inserts rolled back at end.
 BEGIN
  INSERT INTO sales.customer_order (customer_id,purchase_channel,currency_code,order_status)
  VALUES (NULL,'WEB','ZAR','CREATED') RETURNING order_id INTO v_order;
  INSERT INTO finance.payment (order_id,amount,currency_code,payment_status,payment_method)
  VALUES (v_order,100.00,'ZAR','PENDING','CARD'),(v_order,50.00,'ZAR','PENDING','CARD');
  SELECT count(*) INTO v_count FROM finance.payment WHERE order_id=v_order;
  INSERT INTO fm_test_results VALUES ('Multiple payments',CASE WHEN v_count=2 THEN 'PASS' ELSE 'FAIL' END,'Payment rows='||v_count);
 EXCEPTION WHEN OTHERS THEN
  GET STACKED DIAGNOSTICS v_sqlstate=RETURNED_SQLSTATE,v_msg=MESSAGE_TEXT;
  INSERT INTO fm_test_results VALUES ('Multiple payments','FAIL',v_sqlstate||': '||v_msg||' (verify permitted payment status)');
 END;

 -- Test 2: inventory uniqueness; duplicate existing seeded product-location.
 BEGIN
  INSERT INTO inventory.inventory (product_id,location_id,quantity_on_hand,quantity_reserved)
  VALUES (v_product,v_location,2,0);
  INSERT INTO fm_test_results VALUES ('Duplicate inventory','FAIL','Duplicate was accepted');
 EXCEPTION WHEN unique_violation THEN
  INSERT INTO fm_test_results VALUES ('Duplicate inventory','PASS','Unique constraint rejected duplicate product-location');
 WHEN OTHERS THEN
  GET STACKED DIAGNOSTICS v_msg=MESSAGE_TEXT;
  INSERT INTO fm_test_results VALUES ('Duplicate inventory','FAIL',v_msg);
 END;

 -- Test 3: negative stock rejection, update existing record.
 BEGIN
  UPDATE inventory.inventory SET quantity_on_hand=-1 WHERE product_id=v_product AND location_id=v_location;
  INSERT INTO fm_test_results VALUES ('Negative inventory','FAIL','Negative quantity accepted');
 EXCEPTION WHEN check_violation THEN
  INSERT INTO fm_test_results VALUES ('Negative inventory','PASS','CHECK rejected negative stock');
 WHEN OTHERS THEN
  GET STACKED DIAGNOSTICS v_msg=MESSAGE_TEXT;
  INSERT INTO fm_test_results VALUES ('Negative inventory','FAIL',v_msg);
 END;

 -- Test 4: reserved > on hand.
 BEGIN
  UPDATE inventory.inventory SET quantity_reserved=quantity_on_hand+1 WHERE product_id=v_product AND location_id=v_location;
  INSERT INTO fm_test_results VALUES ('Excess reservation','FAIL','Reserved > on hand accepted');
 EXCEPTION WHEN check_violation THEN
  INSERT INTO fm_test_results VALUES ('Excess reservation','PASS','CHECK rejected excess reservation');
 WHEN OTHERS THEN
  GET STACKED DIAGNOSTICS v_msg=MESSAGE_TEXT;
  INSERT INTO fm_test_results VALUES ('Excess reservation','FAIL',v_msg);
 END;

 -- Test 5: duplicate product-supplier combination.
 BEGIN
  INSERT INTO catalog.product_supplier(product_id,supplier_id,supplier_product_code)
  VALUES(v_product,v_supplier,'TEST-ONE');
  INSERT INTO catalog.product_supplier(product_id,supplier_id,supplier_product_code)
  VALUES(v_product,v_supplier,'TEST-TWO');
  INSERT INTO fm_test_results VALUES ('Duplicate product-supplier','FAIL','Duplicate accepted');
 EXCEPTION WHEN unique_violation THEN
  INSERT INTO fm_test_results VALUES ('Duplicate product-supplier','PASS','Unique constraint rejected duplicate pair');
 WHEN OTHERS THEN
  GET STACKED DIAGNOSTICS v_msg=MESSAGE_TEXT;
  INSERT INTO fm_test_results VALUES ('Duplicate product-supplier','FAIL',v_msg);
 END;

 -- Test 6: customer without loyalty account (Charlie from supplied seed).
 SELECT count(*) INTO v_count FROM party.customer c LEFT JOIN party.loyalty_account l ON l.customer_id=c.customer_id
 WHERE lower(c.email)='charlie.brown@example.com' AND l.customer_id IS NULL;
 INSERT INTO fm_test_results VALUES ('Optional loyalty',CASE WHEN v_count=1 THEN 'PASS' ELSE 'FAIL' END,'Non-member customer rows='||v_count);

 -- Test 7: second loyalty account for Alice should fail.
 BEGIN
  INSERT INTO party.loyalty_account(customer_id,membership_status) VALUES(v_customer,'ACTIVE');
  INSERT INTO fm_test_results VALUES ('Duplicate loyalty','FAIL','Duplicate membership accepted');
 EXCEPTION WHEN unique_violation THEN
  INSERT INTO fm_test_results VALUES ('Duplicate loyalty','PASS','One membership per customer enforced');
 WHEN OTHERS THEN
  GET STACKED DIAGNOSTICS v_msg=MESSAGE_TEXT;
  INSERT INTO fm_test_results VALUES ('Duplicate loyalty','FAIL',v_msg);
 END;

 -- Test 8: invalid order item quantity.
 BEGIN
  INSERT INTO sales.customer_order(customer_id,purchase_channel,currency_code,order_status)
  VALUES(NULL,'WEB','ZAR','CREATED') RETURNING order_id INTO v_order;
  INSERT INTO sales.order_item(order_id,product_id,quantity,unit_price_at_sale)
  VALUES(v_order,v_product,0,100.00);
  INSERT INTO fm_test_results VALUES ('Invalid item quantity','FAIL','Zero quantity accepted');
 EXCEPTION WHEN check_violation THEN
  INSERT INTO fm_test_results VALUES ('Invalid item quantity','PASS','CHECK rejected zero quantity');
 WHEN OTHERS THEN
  GET STACKED DIAGNOSTICS v_msg=MESSAGE_TEXT;
  INSERT INTO fm_test_results VALUES ('Invalid item quantity','FAIL',v_msg);
 END;

 -- Test 9: invalid product foreign key.
 BEGIN
  INSERT INTO sales.customer_order(customer_id,purchase_channel,currency_code,order_status)
  VALUES(NULL,'WEB','ZAR','CREATED') RETURNING order_id INTO v_order;
  INSERT INTO sales.order_item(order_id,product_id,quantity,unit_price_at_sale)
  VALUES(v_order,-999999,1,100.00);
  INSERT INTO fm_test_results VALUES ('Invalid product FK','FAIL','Unknown product accepted');
 EXCEPTION WHEN foreign_key_violation THEN
  INSERT INTO fm_test_results VALUES ('Invalid product FK','PASS','FK rejected unknown product');
 WHEN OTHERS THEN
  GET STACKED DIAGNOSTICS v_msg=MESSAGE_TEXT;
  INSERT INTO fm_test_results VALUES ('Invalid product FK','FAIL',v_msg);
 END;
END
$tests$;
SELECT test_name, result, detail FROM fm_test_results ORDER BY test_name;
SELECT count(*) AS failed_tests FROM fm_test_results WHERE result <> 'PASS';
ROLLBACK;
-- After rollback, test inserts and updates are not persisted.
