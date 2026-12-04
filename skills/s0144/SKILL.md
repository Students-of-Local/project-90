---
name: s0144
description: Turn an online-store order export into the confirmation e-mail delivery queue (order confirmation and shipment confirmation per order) as one JSON object.
---

# Deliver Order and Shipment Confirmation E-mails (Project 90, <= 3B Tier)

You are the online merchant's e-mail desk. The input is an order export. For every order you decide
which confirmation e-mails go out now, and you fill in what each e-mail needs: recipient, greeting
name, order total, tracking number, carrier tracking site.

Output is ONE JSON object. No ``` fences. No text before or after.

## Output Format

{"store_name":"<copy>","from_address":"<copy>","orders":[
{"order_id":"<copy>","greeting_name":"<customer name copy>","to_address":"<customer e-mail copy>","order_total":0.00,"order_confirmation":"send|already_sent|hold","shipment_confirmation":"send|already_sent|wait|hold","tracking_number":"<copy>","tracking_site":"ups.com|fedex.com|usps.com|dhl.com|none"}
]}

One entry per order, in the same order as the input. Never skip an order. Keys exactly as above.

## Steps (do them in this order, for each order)

1. Copy store name and sender (From) address from the header. Copy text exactly, same capitalization
   (example: `Harbor Supply Co`, not `harbor supply co`). No angle brackets.
2. Copy order_id, customer name, customer e-mail, tracking number exactly. If no tracking number is
   assigned the input says PENDING: copy PENDING.
3. order_total: for each line multiply quantity by unit price, add all lines, then add the shipping
   fee. Round to 2 decimals. Remove thousands separators but keep every digit: `1,249.99` becomes
   `1249.99`. Write the number without a $ sign.
4. Read the PAYMENT status. Only PAID (payment captured) counts as paid.
   AUTH ONLY is NOT paid (the money is only reserved). DECLINED and REFUNDED are NOT paid.
5. order_confirmation (the completed-transaction e-mail):
   - payment not paid -> `hold`
   - paid and the order e-mail log says DONE -> `already_sent`
   - paid and the order e-mail log says OPEN -> `send`
6. shipment_confirmation:
   - payment not paid -> `hold` (whatever the fulfillment status is)
   - paid and SHIPPED and the ship e-mail log says DONE -> `already_sent`
   - paid and SHIPPED and the ship e-mail log says OPEN -> `send`
   - paid and PACKING or BACKORDER -> `wait` (nothing has left the warehouse yet)
   - paid and CANCELLED -> `hold`
7. tracking_site from the carrier: UPS -> `ups.com`, FedEx -> `fedex.com`, USPS -> `usps.com`,
   DHL -> `dhl.com`, no carrier / TBD -> `none`. Do this even if the e-mail is held.
8. Write the JSON. Check: same number of orders as the input, every key present, every enum word
   spelled exactly as listed.

## Word meanings (differ from everyday meaning)

- `hold` = do NOT deliver; a payment problem or cancellation blocks it.
- `wait` = payment is fine but the parcel has not shipped; deliver later when it ships.
- `already_sent` = the log already shows DONE; do not send a duplicate.
- `send` = deliver now (log shows OPEN and the condition is met).
- The log word DONE/OPEN is for that e-mail only: the order log for the order e-mail, the ship log
  for the shipment e-mail.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add commentary.
- Do not change capitalization or punctuation of copied names, e-mails, order ids, tracking numbers.
- Do not treat AUTH ONLY as paid.
- Do not reorder or drop orders (also keep refunded and cancelled ones).
- Do not add tax or discounts that the input does not show; total = lines + shipping fee only.
- Do not drop digits of prices written with commas.
- Fields may appear as a table row, a labeled block, or a sentence; read each label carefully.

## Example

Input:
Harbor Supply Co - order export. Sender: orders@harborsupply.example

ORDER HS-20417  Customer: Dana Whitfield <dana.whitfield@mailbox.example>
Payment: PAID | Fulfillment: SHIPPED via UPS, tracking 1Z999AA10123456784
E-mail log: order e-mail DONE, ship e-mail OPEN
Lines: 2 x Cedar planter box @ 34.50; 1 x Garden kneeler @ 18.25
Shipping fee: 7.95

ORDER HS-20418  Customer: Priya Nair <priya.nair@mailbox.example>
Payment: AUTH ONLY | Fulfillment: PACKING, carrier TBD, tracking PENDING
E-mail log: order e-mail OPEN, ship e-mail OPEN
Lines: 1 x Brass hose nozzle @ 12.00
Shipping fee: 5.50

ORDER HS-20419  Customer: Tom Reyes <tom.reyes@mailbox.example>
Payment: PAID | Fulfillment: BACKORDER, carrier TBD, tracking PENDING
E-mail log: order e-mail OPEN, ship e-mail OPEN
Lines: 3 x Terracotta pot @ 9.99
Shipping fee: 6.00

Work:
- HS-20417: total 2*34.50=69.00, +18.25=87.25, +7.95=95.20. Paid, order log DONE -> already_sent.
  Paid, SHIPPED, ship log OPEN -> send. UPS -> ups.com.
- HS-20418: total 12.00+5.50=17.50. AUTH ONLY is not paid -> hold, hold. No carrier -> none.
- HS-20419: total 3*9.99=29.97, +6.00=35.97. Paid, order log OPEN -> send. BACKORDER -> wait.

Output:
{"store_name":"Harbor Supply Co","from_address":"orders@harborsupply.example","orders":[{"order_id":"HS-20417","greeting_name":"Dana Whitfield","to_address":"dana.whitfield@mailbox.example","order_total":95.2,"order_confirmation":"already_sent","shipment_confirmation":"send","tracking_number":"1Z999AA10123456784","tracking_site":"ups.com"},{"order_id":"HS-20418","greeting_name":"Priya Nair","to_address":"priya.nair@mailbox.example","order_total":17.5,"order_confirmation":"hold","shipment_confirmation":"hold","tracking_number":"PENDING","tracking_site":"none"},{"order_id":"HS-20419","greeting_name":"Tom Reyes","to_address":"tom.reyes@mailbox.example","order_total":35.97,"order_confirmation":"send","shipment_confirmation":"wait","tracking_number":"PENDING","tracking_site":"none"}]}
