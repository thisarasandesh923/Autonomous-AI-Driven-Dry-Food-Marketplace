import { navigate } from '../../app/navigation'
import { Notice, RequestState } from '../../components/marketplace/States'
import { useAuth } from '../../features/auth/AuthContext'
import { sellerApi } from '../../features/seller/api'
import { SellerProductForm } from '../../features/seller/components/SellerProductForm'
import { useSellerProducts } from '../../features/seller/useSellerProducts'
import { SellerLayout } from '../../layouts/SellerLayout'

function ProductEditor({ userId, request, productId, onSave }) {
  const resource = useSellerProducts(userId, request)
  const product = resource.data?.items.find(
    ({ id }) => String(id) === productId,
  )
  return (
    <RequestState {...resource}>
      {product ? (
        <SellerProductForm product={product} onSave={onSave} />
      ) : (
        <Notice error>
          Product not found in your inventory.{' '}
          <a href="/seller/products">Back to My Products</a>
        </Notice>
      )}
    </RequestState>
  )
}

export function SellerProductFormPage({ productId }) {
  const { user, request } = useAuth()
  const title = productId ? 'Edit Product' : 'Add Product'

  async function save(body, signal) {
    if (productId) await sellerApi.update(request, productId, body, signal)
    else await sellerApi.create(request, body, signal)
    if (!signal.aborted)
      navigate('/seller/products', {
        replace: true,
        state: { sellerProductSaved: productId ? 'updated' : 'created' },
      })
  }

  return (
    <SellerLayout user={user}>
      <title>{`${title} · DryLeaf`}</title>
      <header className="seller-title seller-product-heading">
        <div>
          <h1>{title}</h1>
          <p>
            {productId
              ? 'Update the details buyers see for this pack.'
              : 'Create one listing for one pack size. Your product becomes active when you save it.'}
          </p>
        </div>
      </header>
      {productId ? (
        <ProductEditor
          userId={user.id}
          request={request}
          productId={productId}
          onSave={save}
        />
      ) : (
        <SellerProductForm onSave={save} />
      )}
    </SellerLayout>
  )
}
