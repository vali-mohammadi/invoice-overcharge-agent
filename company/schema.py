"""Shapes of the SAP entities the stand-in serves.

Names, keys and types follow SAP's published service definitions: https://api.sap.com/api/API_BILLING_DOCUMENT_SRV/overview
and https://api.sap.com/api/API_SLSPRICINGCONDITIONRECORD_SRV/overview. Only the
fields the case needs are stored; real SAP returns many more.

Types: s = Edm.String, d3/d9/d0 = Edm.Decimal with that scale, date = Edm.DateTime
(date only), dto = Edm.DateTimeOffset, b = Edm.Boolean.
"""
BILLING = 'API_BILLING_DOCUMENT_SRV'
PRICING = 'API_SLSPRICINGCONDITIONRECORD_SRV'

ENTITIES = {
    'A_BillingDocument': dict(service=BILLING, keys=['BillingDocument'], fields=dict(
        BillingDocument='s', BillingDocumentType='s', CreationDate='date', LastChangeDateTime='dto',
        SalesOrganization='s', DistributionChannel='s', Division='s', BillingDocumentDate='date',
        BillingDocumentIsCancelled='b', CancelledBillingDocument='s', TotalNetAmount='d3',
        TransactionCurrency='s', TaxAmount='d3', TotalGrossAmount='d3', SoldToParty='s', PayerParty='s',
        OverallBillingStatus='s'),
        nav=dict(to_Item=('A_BillingDocumentItem', 'many', ['BillingDocument']),
                 to_PricingElement=('A_BillingDocumentPrcgElmnt', 'many', ['BillingDocument']))),
    'A_BillingDocumentItem': dict(service=BILLING, keys=['BillingDocument', 'BillingDocumentItem'], fields=dict(
        BillingDocument='s', BillingDocumentItem='s', Material='s', BillingDocumentItemText='s',
        BillingQuantity='d3', BillingQuantityUnit='s', BillingQuantityInBaseUnit='d3', BaseUnit='s',
        BillingToBaseQuantityNmrtr='d0', BillingToBaseQuantityDnmntr='d0', NetAmount='d3', TaxAmount='d3',
        TransactionCurrency='s', PricingDate='date', SalesDocument='s', SalesDocumentItem='s',
        ReferenceSDDocument='s', ReferenceSDDocumentItem='s'),
        nav=dict(to_PricingElement=('A_BillingDocumentItemPrcgElmnt', 'many', ['BillingDocument', 'BillingDocumentItem']),
                 to_BillingDocument=('A_BillingDocument', 'one', ['BillingDocument']))),
    'A_BillingDocumentItemPrcgElmnt': dict(service=BILLING,
        keys=['BillingDocument', 'BillingDocumentItem', 'PricingProcedureStep', 'PricingProcedureCounter'], fields=dict(
        BillingDocument='s', BillingDocumentItem='s', PricingProcedureStep='s', PricingProcedureCounter='s',
        ConditionType='s', ConditionRecord='s', ConditionRateValue='d9', ConditionCurrency='s',
        ConditionQuantity='d0', ConditionQuantityUnit='s', ConditionBaseValue='d9', ConditionAmount='d3',
        TransactionCurrency='s', ConditionCalculationType='s', ConditionClass='s', ConditionOrigin='s',
        ConditionIsManuallyChanged='b', ConditionIsForStatistics='b', ConditionInactiveReason='s'),
        nav=dict(to_BillingDocument=('A_BillingDocument', 'one', ['BillingDocument']),
                 to_BillingDocumentItem=('A_BillingDocumentItem', 'one', ['BillingDocument', 'BillingDocumentItem']))),
    'A_BillingDocumentPrcgElmnt': dict(service=BILLING,
        keys=['BillingDocument', 'PricingProcedureStep', 'PricingProcedureCounter'], fields=dict(
        BillingDocument='s', PricingProcedureStep='s', PricingProcedureCounter='s', ConditionType='s',
        ConditionRateValue='d9', ConditionAmount='d3', TransactionCurrency='s'), nav={}),
    'A_SlsPrcgConditionRecord': dict(service=PRICING, keys=['ConditionRecord'], fields=dict(
        ConditionRecord='s', ConditionSequentialNumber='s', ConditionTable='s', ConditionApplication='s',
        ConditionType='s', ConditionValidityStartDate='date', ConditionValidityEndDate='date',
        CreatedByUser='s', CreationDate='date', ConditionCalculationType='s', ConditionRateValue='d3',
        ConditionRateValueUnit='s', ConditionQuantity='d0', ConditionQuantityUnit='s',
        ConditionToBaseQtyNmrtr='d0', ConditionToBaseQtyDnmntr='d0', BaseUnit='s',
        ConditionIsDeleted='b', ConditionReleaseStatus='s'),
        nav=dict(to_SlsPrcgCndnRecdValidity=('A_SlsPrcgCndnRecdValidity', 'many', ['ConditionRecord']),
                 to_SlsPrcgCndnRecordScale=('A_SlsPrcgCndnRecordScale', 'many', ['ConditionRecord']))),
    'A_SlsPrcgCndnRecdValidity': dict(service=PRICING, keys=['ConditionRecord', 'ConditionValidityEndDate'], fields=dict(
        ConditionRecord='s', ConditionValidityEndDate='date', ConditionValidityStartDate='date',
        ConditionApplication='s', ConditionType='s', ConditionReleaseStatus='s', Customer='s', SoldToParty='s',
        Material='s', SalesOrganization='s', DistributionChannel='s', TransactionCurrency='s'),
        nav=dict(to_SlsPrcgConditionRecord=('A_SlsPrcgConditionRecord', 'one', ['ConditionRecord']))),
    'A_SlsPrcgCndnRecordScale': dict(service=PRICING,
        keys=['ConditionRecord', 'ConditionSequentialNumber', 'ConditionScaleLine'], fields=dict(
        ConditionRecord='s', ConditionSequentialNumber='s', ConditionScaleLine='s', ConditionScaleQuantity='d3',
        ConditionScaleQuantityUnit='s', ConditionRateValue='d3', ConditionRateValueUnit='s'), nav={}),
}
EDM = dict(s='Edm.String', d3='Edm.Decimal', d9='Edm.Decimal', d0='Edm.Decimal', date='Edm.DateTime',
           dto='Edm.DateTimeOffset', b='Edm.Boolean')
